"""
Client for the newer Denon/Marantz web control API (port 11080).

Recent Denon/Marantz receivers (HEOS era, e.g. the Marantz CINEMA / Denon
AVR-X series) serve an internal control API on port 11080 that the
``denonavr`` library does not use. Unlike ``denonavr``'s static
``SOUND_MODE_MAPPING``, this endpoint returns the *real* list of sound modes
the receiver currently offers for the active input/signal, and which one is
selected:

    GET http://<host>:11080/ajax/control/get_config?type=9
    -> <SoundModeSettings>
         <Genre>1</Genre>
         <SoundMode><List>
           <Item index="1" selected="2">Stereo</Item>
           <Item index="3" selected="1">DTS Neural:X</Item>   (selected="1" = active)
           ...
         </List></SoundMode>
       </SoundModeSettings>

Selecting a mode uses the item's index:

    GET http://<host>:11080/ajax/control/set_config?type=4&data=<SoundMode>3</SoundMode>

Older receivers do not serve this port; callers must treat a ``None`` result
as "not supported" and fall back to the library behaviour.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import cached_property
from typing import TYPE_CHECKING
from xml.etree import ElementTree as ET

import httpx

if TYPE_CHECKING:
    from collections.abc import Sequence

_LOGGER = logging.getLogger(__name__)

WEBAPI_PORT = 11080
_TIMEOUT = 4.0
_GET_SOUND_MODE_TYPE = 9
# The live status blocks all live under the "info" section:
#   /ajax/info/get_config?type=1 -> <Information> (source / signal / decoding)
#   /ajax/info/get_config?type=2 -> <Audio>       (volume / input signal / speakers)
#   /ajax/info/get_config?type=3 -> <Video>       (HDMI in/out status)
# (The /ajax/audio/ section serves the audio *setup menu*, not the live status.)
_GET_INFORMATION_TYPE = 1
_GET_AUDIO_TYPE = 2
_GET_VIDEO_TYPE = 3
_SET_TYPE = 4

# Placeholder the receiver uses for "no value" in the info endpoints.
_NO_VALUE = "---"

# Channel index -> label, taken from the receiver's own web app (the
# ``InputSignal`` and ``ActiveSpeaker`` tables served on port 11080). Both
# share one index space; ActiveSpeaker covers more speaker positions (heights,
# tops, wides, ...) than the input-signal display.
INPUT_SIGNAL_CHANNELS: dict[int, str] = {
    0: "FL",
    1: "FR",
    2: "C",
    3: "LFE",
    5: "SL",
    6: "SR",
    7: "SBL",
    8: "SBR",
    9: "SB",
    10: "FWL",
    11: "FWR",
    12: "FHL",
    13: "FHR",
    24: "SHL",
    25: "SHR",
    30: "CH",
    31: "TS",
    35: "EXT",
}
ACTIVE_SPEAKER_CHANNELS: dict[int, str] = {
    0: "FL",
    1: "FR",
    2: "C",
    3: "SW",
    5: "SL",
    6: "SR",
    7: "SBL",
    8: "SBR",
    9: "SB",
    10: "FWL",
    11: "FWR",
    12: "FHL",
    13: "FHR",
    14: "FDL",
    15: "FDR",
    16: "TFL",
    17: "TFR",
    18: "TML",
    19: "TMR",
    20: "SDL",
    21: "SDR",
    22: "TRL",
    23: "TRR",
    24: "SHL",
    25: "SHR",
    26: "RHL",
    27: "RHR",
    28: "BDL",
    29: "BDR",
    30: "CH",
    31: "TS",
}

# Per-speaker value: "2" = active (present in the signal / speaker playing),
# "1" = available but idle, "0" = not present.
_CHANNEL_ACTIVE = "2"

# A "display" attribute of "3" means the receiver shows that item as active
# (e.g. Audyssey vs Dirac Live room correction). An ALLM/QFT value of "1"
# means the feature is on.
_DISPLAY_ACTIVE = "3"
_FEATURE_ON = "1"


@dataclass(frozen=True)
class SoundModeItem:
    """A single selectable sound mode reported by the receiver."""

    index: int
    name: str
    selected: bool


@dataclass(frozen=True)
class SoundModeSettings:
    """The receiver's current sound-mode list for the active input."""

    genre: int | None
    items: Sequence[SoundModeItem]

    # Performance optimization: Memoize derived properties on immutable
    # SoundModeSettings. Multiple Home Assistant entities (MediaPlayer and
    # SoundModeSelect) repeatedly query .names and .current during every state
    # read. Caching prevents repeatedly allocating new lists and running O(N)
    # linear scans. _indices provides O(1) mode index lookups.
    @cached_property
    def names(self) -> list[str]:
        """Return the selectable sound-mode names, in receiver order."""
        return [item.name for item in self.items]

    @cached_property
    def current(self) -> str | None:
        """Return the name of the currently selected sound mode."""
        for item in self.items:
            if item.selected:
                return item.name
        return None

    @cached_property
    def _indices(self) -> dict[str, int]:
        """Return mapping from sound-mode name to receiver index for O(1) lookup."""
        return {item.name: item.index for item in self.items}

    def index_for(self, name: str) -> int | None:
        """Return the receiver index for a mode name, if present."""
        return self._indices.get(name)


def _base_url(host: str) -> str:
    return f"http://{host}:{WEBAPI_PORT}/ajax/control"


def _parse_sound_modes(text: str) -> SoundModeSettings | None:
    """Parse a get_config?type=9 XML body."""
    try:
        root = ET.fromstring(text)  # noqa: S314 - trusted local device
    except ET.ParseError:
        return None
    if root.tag != "SoundModeSettings":
        return None
    genre_text = root.findtext("Genre")
    genre = int(genre_text) if genre_text and genre_text.isdigit() else None
    items: list[SoundModeItem] = []
    for item in root.findall("./SoundMode/List/Item"):
        index_attr = item.get("index")
        name = (item.text or "").strip()
        if not index_attr or not index_attr.isdigit() or not name:
            continue
        items.append(
            SoundModeItem(
                index=int(index_attr),
                name=name,
                selected=item.get("selected") == "1",
            )
        )
    if not items:
        return None
    return SoundModeSettings(genre=genre, items=items)


async def async_get_sound_mode_settings(
    client: httpx.AsyncClient, host: str
) -> SoundModeSettings | None:
    """Fetch the real sound-mode list, or None if the API is unavailable."""
    try:
        response = await client.get(
            f"{_base_url(host)}/get_config",
            params={"type": _GET_SOUND_MODE_TYPE},
            timeout=_TIMEOUT,
        )
        response.raise_for_status()
    except (httpx.HTTPError, OSError) as err:
        _LOGGER.debug("Web API sound-mode read failed for %s: %s", host, err)
        return None
    return _parse_sound_modes(response.text)


async def _async_set(
    client: httpx.AsyncClient, host: str, data: str, what: str
) -> bool:
    try:
        response = await client.get(
            f"{_base_url(host)}/set_config",
            params={"type": _SET_TYPE, "data": data},
            timeout=_TIMEOUT,
        )
        response.raise_for_status()
    except (httpx.HTTPError, OSError) as err:
        _LOGGER.debug("Web API %s set failed for %s: %s", what, host, err)
        return False
    return True


async def async_select_sound_mode(
    client: httpx.AsyncClient, host: str, index: int
) -> bool:
    """Select a sound mode by its receiver index. Return True on success."""
    return await _async_set(
        client, host, f"<SoundMode>{index}</SoundMode>", "sound-mode"
    )


async def async_select_genre(client: httpx.AsyncClient, host: str, index: int) -> bool:
    """Select a sound category (genre) by its 1-based index."""
    return await _async_set(client, host, f"<Genre>{index}</Genre>", "genre")


@dataclass(frozen=True)
class AudioInfo:
    """Current audio status (active channels) from the port-11080 web API."""

    input_signal: list[str]
    active_speakers: list[str]
    dirac_active: bool = False
    dirac_name: str | None = None

    @property
    def input_signal_text(self) -> str | None:
        """Return the input-signal channels as text, or None when empty."""
        return " ".join(self.input_signal) or None

    @property
    def active_speakers_text(self) -> str | None:
        """Return the active-speaker channels as text, or None when empty."""
        return " ".join(self.active_speakers) or None

    @property
    def dirac_state(self) -> str:
        """Return the Dirac Live state: its filter name, "On" or "Off"."""
        if not self.dirac_active:
            return "Off"
        return self.dirac_name or "On"


def _active_channels(parent: ET.Element | None, names: dict[int, str]) -> list[str]:
    """Return the labels of the active (value "2") speakers in a section."""
    channels: list[str] = []
    if parent is None:
        return channels
    for item in parent.findall("./List/Speaker"):
        index_attr = item.get("index")
        if (
            index_attr
            and index_attr.isdigit()
            and (item.text or "").strip() == _CHANNEL_ACTIVE
        ):
            name = names.get(int(index_attr))
            if name:
                channels.append(name)
    return channels


def _parse_audio(text: str) -> AudioInfo | None:
    """Parse an audio get_config?type=1 XML body."""
    try:
        root = ET.fromstring(text)  # noqa: S314 - trusted local device
    except ET.ParseError:
        return None
    if root.tag != "Audio":
        return None
    dirac = root.find("DiracLive")
    dirac_active = dirac is not None and dirac.get("display") == _DISPLAY_ACTIVE
    dirac_name = _child_text(dirac, "Name") if dirac is not None else None
    return AudioInfo(
        input_signal=_active_channels(root.find("InputSignal"), INPUT_SIGNAL_CHANNELS),
        active_speakers=_active_channels(
            root.find("ActiveSpeaker"), ACTIVE_SPEAKER_CHANNELS
        ),
        dirac_active=dirac_active,
        dirac_name=dirac_name,
    )


async def async_get_audio_info(
    client: httpx.AsyncClient, host: str
) -> AudioInfo | None:
    """Fetch the active input-signal / speaker channels, or None if absent."""
    try:
        response = await client.get(
            f"http://{host}:{WEBAPI_PORT}/ajax/info/get_config",
            params={"type": _GET_AUDIO_TYPE},
            timeout=_TIMEOUT,
        )
        response.raise_for_status()
    except (httpx.HTTPError, OSError) as err:
        _LOGGER.debug("Web API audio read failed for %s: %s", host, err)
        return None
    return _parse_audio(response.text)


def _clean(value: str | None) -> str | None:
    """Return a stripped value, or None when empty or the "---" placeholder."""
    if value is None:
        return None
    text = value.strip()
    if not text or text == _NO_VALUE:
        return None
    return text


def _child_text(parent: ET.Element, tag: str) -> str | None:
    """Return the cleaned text of a direct child element, if present."""
    child = parent.find(tag)
    return _clean(child.text) if child is not None else None


@dataclass(frozen=True)
class Information:
    """The receiver's current source / signal / decoding (info type 1)."""

    source: str | None
    signal: str | None
    sound: str | None


def _parse_information(text: str) -> Information | None:
    """Parse an info get_config?type=1 XML body."""
    try:
        root = ET.fromstring(text)  # noqa: S314 - trusted local device
    except ET.ParseError:
        return None
    if root.tag != "Information":
        return None
    return Information(
        source=_child_text(root, "Source"),
        signal=_child_text(root, "Signal"),
        sound=_child_text(root, "Sound"),
    )


async def async_get_information(
    client: httpx.AsyncClient, host: str
) -> Information | None:
    """Fetch the current source / signal / decoding, or None if absent."""
    try:
        response = await client.get(
            f"http://{host}:{WEBAPI_PORT}/ajax/info/get_config",
            params={"type": _GET_INFORMATION_TYPE},
            timeout=_TIMEOUT,
        )
        response.raise_for_status()
    except (httpx.HTTPError, OSError) as err:
        _LOGGER.debug("Web API information read failed for %s: %s", host, err)
        return None
    return _parse_information(response.text)


@dataclass(frozen=True)
class VideoInfo:
    """The receiver's current HDMI video status (info type 3)."""

    resolution_in: str | None
    resolution_out: str | None
    hdr_in: str | None
    hdr_out: str | None
    color_space_in: str | None
    color_space_out: str | None
    colorimetry_in: str | None
    colorimetry_out: str | None
    pixel_depth_in: str | None
    pixel_depth_out: str | None
    frl_in: str | None = None
    frl_out: str | None = None
    allm: bool | None = None
    qft: bool | None = None

    @property
    def attributes(self) -> dict[str, str]:
        """Return every populated video field as a flat attribute mapping."""
        fields = {
            "resolution_in": self.resolution_in,
            "resolution_out": self.resolution_out,
            "hdr_in": self.hdr_in,
            "hdr_out": self.hdr_out,
            "color_space_in": self.color_space_in,
            "color_space_out": self.color_space_out,
            "colorimetry_in": self.colorimetry_in,
            "colorimetry_out": self.colorimetry_out,
            "pixel_depth_in": self.pixel_depth_in,
            "pixel_depth_out": self.pixel_depth_out,
            "frl_in": self.frl_in,
            "frl_out": self.frl_out,
        }
        return {key: value for key, value in fields.items() if value is not None}

    @property
    def input_attributes(self) -> dict[str, str]:
        """Return the populated *incoming* video fields (HDMI input side)."""
        fields = {
            "resolution": self.resolution_in,
            "hdr": self.hdr_in,
            "color_space": self.color_space_in,
            "colorimetry": self.colorimetry_in,
            "pixel_depth": self.pixel_depth_in,
            "frl": self.frl_in,
        }
        return {key: value for key, value in fields.items() if value is not None}

    @property
    def output_attributes(self) -> dict[str, str]:
        """Return the populated *outgoing* video fields (HDMI output side)."""
        fields = {
            "resolution": self.resolution_out,
            "hdr": self.hdr_out,
            "color_space": self.color_space_out,
            "colorimetry": self.colorimetry_out,
            "pixel_depth": self.pixel_depth_out,
            "frl": self.frl_out,
        }
        return {key: value for key, value in fields.items() if value is not None}


def _in_out(root: ET.Element, tag: str) -> tuple[str | None, str | None]:
    """Return the (Input, Output) cleaned text pair under ``tag``."""
    section = root.find(tag)
    if section is None:
        return None, None
    return _child_text(section, "Input"), _child_text(section, "Output")


def _parse_video(text: str) -> VideoInfo | None:
    """Parse an info get_config?type=3 XML body."""
    try:
        root = ET.fromstring(text)  # noqa: S314 - trusted local device
    except ET.ParseError:
        return None
    if root.tag != "Video":
        return None
    resolution_in, resolution_out = _in_out(root, "Resolution")
    hdr_in, hdr_out = _in_out(root, "HDR")
    color_space_in, color_space_out = _in_out(root, "ColorSpace")
    colorimetry_in, colorimetry_out = _in_out(root, "Colorimetry")
    pixel_depth_in, pixel_depth_out = _in_out(root, "PixelDepth")
    frl_in, frl_out = _in_out(root, "FRLRate")
    allm_raw = _child_text(root, "ALLM")
    qft_raw = _child_text(root, "QFT")
    return VideoInfo(
        resolution_in=resolution_in,
        resolution_out=resolution_out,
        hdr_in=hdr_in,
        hdr_out=hdr_out,
        color_space_in=color_space_in,
        color_space_out=color_space_out,
        colorimetry_in=colorimetry_in,
        colorimetry_out=colorimetry_out,
        pixel_depth_in=pixel_depth_in,
        pixel_depth_out=pixel_depth_out,
        frl_in=frl_in,
        frl_out=frl_out,
        allm=None if allm_raw is None else allm_raw == _FEATURE_ON,
        qft=None if qft_raw is None else qft_raw == _FEATURE_ON,
    )


async def async_get_video_info(
    client: httpx.AsyncClient, host: str
) -> VideoInfo | None:
    """Fetch the current HDMI video status, or None if absent."""
    try:
        response = await client.get(
            f"http://{host}:{WEBAPI_PORT}/ajax/info/get_config",
            params={"type": _GET_VIDEO_TYPE},
            timeout=_TIMEOUT,
        )
        response.raise_for_status()
    except (httpx.HTTPError, OSError) as err:
        _LOGGER.debug("Web API video read failed for %s: %s", host, err)
        return None
    return _parse_video(response.text)
