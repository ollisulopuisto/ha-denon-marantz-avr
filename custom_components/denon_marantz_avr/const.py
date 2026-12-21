"""Constants for Denon/Marantz AVR."""

from datetime import timedelta

from homeassistant.const import Platform

DOMAIN = "denon_marantz_avr"

PLATFORMS = [
    Platform.MEDIA_PLAYER,
    Platform.NUMBER,
    Platform.BUTTON,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]


CONF_SHOW_ALL_SOURCES = "show_all_sources"
CONF_ZONE2 = "zone2"
CONF_ZONE3 = "zone3"
CONF_MANUFACTURER = "manufacturer"
CONF_SERIAL_NUMBER = "serial_number"
CONF_UPDATE_AUDYSSEY = "update_audyssey"
CONF_USE_TELNET = "use_telnet"
CONF_FOLDER_ART_URL = "folder_art_url"

DEFAULT_SHOW_SOURCES = False
DEFAULT_TIMEOUT = 5
DEFAULT_ZONE2 = False
DEFAULT_ZONE3 = False
DEFAULT_UPDATE_AUDYSSEY = False
DEFAULT_USE_TELNET = False
DEFAULT_FOLDER_ART_URL = ""

# Channel volume constants
CHANNEL_MAP = {
    "FL": "Front Left",
    "FR": "Front Right",
    "C": "Center",
    "SL": "Surround Left",
    "SR": "Surround Right",
    "SW": "Subwoofer",
    "SW2": "Subwoofer 2",
    "SW3": "Subwoofer 3",
    "SW4": "Subwoofer 4",
    "SB": "Surround Back",
    "SBL": "Surround Back Left",
    "SBR": "Surround Back Right",
    "FHL": "Front Height Left",
    "FHR": "Front Height Right",
    "FWL": "Front Wide Left",
    "FWR": "Front Wide Right",
    "TFL": "Top Front Left",
    "TFR": "Top Front Right",
    "TML": "Top Middle Left",
    "TMR": "Top Middle Right",
    "TRL": "Top Rear Left",
    "TRR": "Top Rear Right",
    "RHL": "Rear Height Left",
    "RHR": "Rear Height Right",
    "FDL": "Front Dolby Left",
    "FDR": "Front Dolby Right",
    "SDL": "Surround Dolby Left",
    "SDR": "Surround Dolby Right",
    "BDL": "Back Dolby Left",
    "BDR": "Back Dolby Right",
    "SHL": "Surround Height Left",
    "SHR": "Surround Height Right",
    "TS": "Top Surround",
    "CH": "Center Height",
}

# Channels whose entities are enabled by default. The others (extra
# subwoofers, surround back, height, wide and Atmos channels) are created
# disabled: enable the ones your speaker layout uses.
DEFAULT_ENABLED_CHANNELS = frozenset({"FL", "FR", "C", "SL", "SR", "SW"})

# Protocol value to dB conversion
# Protocol: 38-62 (integer), Display: -12.0 to +12.0 dB (float)
MIN_CHANNEL_VOLUME_DB = -12.0
MAX_CHANNEL_VOLUME_DB = 12.0
CHANNEL_VOLUME_STEP_DB = 0.5
MIN_CHANNEL_VOLUME_PROTOCOL = 38
MAX_CHANNEL_VOLUME_PROTOCOL = 62

# Telnet connection settings for CV commands
CV_TELNET_PORT = 23
CV_TELNET_TIMEOUT = 5.0

# Zone prefixes for multi-zone command prefixes
ZONE_PREFIXES = {
    "Main": "",
    "Zone2": "Z2",
    "Zone3": "Z3",
}

# Audyssey / Eco controls (from the denonavr-controls layer, now native)
CONTROLS_SCAN_INTERVAL = timedelta(seconds=30)
DEFAULT_POWER_OFF_DELAY = 5
DEFAULT_POWER_ON_DELAY = 12
ECO_MODE_OPTIONS = ["Off", "Auto", "On"]

# Speaker preset slots (the receiver exposes presets 1 and 2)
SPEAKER_PRESET_OPTIONS = ["1", "2"]

# Smart Select (Marantz) / Quick Select (Denon) preset recall, via the direct
# HTTP command endpoint. Marantz units expose 4 presets, Denon up to 5.
SMART_SELECT_COMMAND = "/goform/formiPhoneAppDirect.xml?MSSMART{number}"
QUICK_SELECT_COMMAND = "/goform/formiPhoneAppDirect.xml?MSQUICK{number}"
MARANTZ_SMART_SELECT_COUNT = 4
DENON_QUICK_SELECT_COUNT = 5

# Sound-mode categories ("genre") on the web API. The receiver reports the
# current category as a 1-based number; these are its labels in that order.
SOUND_CATEGORY_OPTIONS = ["Movie", "Music", "Game", "Pure"]

# Audio delay (ms) and sleep timer (minutes) ranges, per the denonavr protocol
MIN_DELAY_TIME_MS = 0
MAX_DELAY_TIME_MS = 999
MIN_SLEEP_MINUTES = 0
MAX_SLEEP_MINUTES = 120
