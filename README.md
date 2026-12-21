# Denon & Marantz AVR for Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![GitHub Release](https://img.shields.io/github/v/release/TheFab21/ha-denon-marantz-avr?style=flat&color=blue)](https://github.com/TheFab21/ha-denon-marantz-avr/releases/latest)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-%3E%3D2025.1.0-green.svg)](https://www.home-assistant.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A **complete** custom Home Assistant integration for Denon and Marantz A/V
network receivers. It merges three community projects into a single component
with **one config entry, one connection to the receiver, and one device** in
Home Assistant:

- A full **media player** (HTTP control + real-time Telnet push, multi-zone).
- Per-channel **volume** controls (`number` entities, in dB).
- The extra **Audyssey / Eco controls** that the core integration does not
  expose — Dynamic EQ, Dynamic Volume, Reference Level Offset, MultiEQ, Eco
  mode, plus *Refresh Audyssey* and *Recover audio* buttons.

> **Domain:** `denon_marantz_avr` — deliberately distinct from the built-in
> `denonavr` integration. Using a brand-new domain means this component never
> shadows or conflicts with a core Home Assistant integration and keeps working
> across Home Assistant upgrades. You can even run it side by side with the
> official integration while you migrate.
>
> **Once migrated, remove the official `denonavr` entry for that receiver.**
> Running both doubles the connections to the receiver — including a second
> Telnet client, which these receivers handle poorly — and its media player
> still publishes broken artwork URLs (`…/aios_device/%22%22`). Likewise, this
> integration already provides a HEOS streaming player, so the official `heos`
> entry is only needed for other HEOS devices or grouping.

If this project is useful to you, you can support its development:

<a href="https://buymeacoffee.com/thefab21" target="_blank"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-black.png" alt="Buy Me A Coffee" height="41" width="174"></a>

## Features

| Area | What you get |
|------|--------------|
| **Media player** | Power, volume (set/step/mute), source selection, sound-mode selection, transport controls and now-playing metadata for network sources |
| **Real sound-mode list** | On recent receivers (HEOS-era, port 11080) the sound-mode list is read live from the device, so only the modes actually available for the current input are shown — with automatic fallback to the library list on older models |
| **Sound category** | On recent receivers, a sound-mode category (genre) selector read live from the device — picking a category re-shapes the surround modes on offer (`select`) |
| **Sound mode** | The active sound mode as a stand-alone dropdown (`select`), in addition to the media player's own control — using the same real, device-reported list |
| **Input signal & active speakers** | On recent receivers, two `sensor` entities read live from the device: the channels present in the incoming audio (e.g. `FL FR`) and the speakers actually being driven (e.g. `FL FR C SL SR`) — handy to see at a glance whether a source is 2.0, 5.1, Atmos… |
| **Signal & video status** | More live `sensor` entities on recent receivers: incoming **audio format** (PCM, Dolby, DTS…), the active **decoded mode** (e.g. DTS Neural:X), separate **video input** and **video output** sensors (resolution as the state, with HDR / color space / colorimetry / pixel depth / FRL rate in attributes — so you can see what the receiver is converting, e.g. 10‑bit in → 8‑bit out) and a dedicated **HDR** sensor (handy for bias-lighting automations) |
| **HEOS built in** | On receivers with HEOS, the **same media player** becomes a full HEOS player while a network source is selected: now-playing with cover art, progress, play/pause/stop/next/previous, repeat/shuffle, **HEOS favorites in the source list**, media browsing and `play_media` — including **playing a whole folder/container** (e.g. a DLNA directory) — via `pyheos`. One media player instead of two. The former separate *HEOS streaming* entity is kept for existing setups but disabled by default on new installs. Nothing changes on models without HEOS |
| **Multi-zone** | Main Zone plus optional Zone 2 and Zone 3 as separate entities |
| **Real-time updates** | Telnet push connection (`local_push`) for instant state changes, with HTTP fallback |
| **Discovery** | SSDP auto-discovery of Denon, Denon Professional and Marantz receivers |
| **Native brand icon** | Ships its own icon bundled in the integration, served by Home Assistant 2026.3+ via the local brands proxy — no separate `home-assistant/brands` submission needed |
| **Channel volume** | Per-channel trim as `number` entities in dB. Front L/R, Center, Surround L/R and Subwoofer are enabled by default; the other channels of the protocol (extra subwoofers, surround back, height, wide and Atmos channels such as Top Middle L/R) are created disabled: enable the ones your speakers use. A channel is available while the receiver reports its level |
| **Audyssey** | Dynamic EQ (`switch`), Dynamic Volume / Reference Level Offset / MultiEQ (`select`) |
| **Eco mode** | Off / Auto / On (`select`) |
| **Advanced audio** | Dialog Enhancer, M‑DAX / Audio Restorer, DRC, Bluetooth output, Speaker preset (`select`); Bluetooth transmitter, Graphic EQ (`switch`); audio delay, sleep timer (`number`) — capability-detected, Telnet only |
| **Smart/Quick Select** | Recall a Smart Select (Marantz) / Quick Select (Denon) preset — source, volume, sound mode and more in one step (`select`) |
| **Buttons** | Refresh Audyssey, Recover audio (soft power-cycle that restores the previous input) |
| **Services** | `get_command`, `set_dynamic_eq`, `update_audyssey` |

## Supported devices

- Denon AVR network receivers
- Denon Professional AVR receivers
- Marantz AVR network receivers

## Installation

### HACS — custom repository (recommended)

This integration is distributed as a **HACS custom repository**. It is not in
the HACS default store on purpose: HACS does not list integrations that overlap
with a Home Assistant core integration (here, the core `denonavr`), so a custom
repository is the intended way to install it. Installation and updates then work
exactly like any other HACS integration.

**One click** (Home Assistant 2025.x+ with HACS installed):

[![Open your Home Assistant instance and open this repository inside HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=TheFab21&repository=ha-denon-marantz-avr&category=integration)

**Or manually:**

1. In HACS, open the three-dot menu → **Custom repositories**.
2. Add `https://github.com/TheFab21/ha-denon-marantz-avr` with category **Integration**.
3. Install **Denon & Marantz AVR** and restart Home Assistant.

### Manual

1. Copy `custom_components/denon_marantz_avr` into your Home Assistant
   `config/custom_components` directory.
2. Restart Home Assistant.

## Configuration

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **Denon & Marantz AVR**.
3. Leave the address blank to auto-discover, or enter the receiver's IP address.

Discovered receivers are also offered automatically as a notification.

### Options

After setup, open the integration options to configure:

- **Show all sources** — list every input source, including hidden ones.
- **Set up Zone 2 / Zone 3** — add extra zone media players.
- **Use Telnet connection** — real-time push updates (enabled by default for new
  installs). Only one Telnet client can be connected to the receiver at a time.
- **Update Audyssey settings** — also poll Audyssey values with the media player.
- **Folder artwork service URL** *(optional)* — URL of an external HTTP service
  that returns cover art for HEOS/DLNA folders that don't provide it. When set,
  folders browsed over HEOS get artwork from it. Leave empty to disable. A
  ready-to-run MiniDLNA example (contributed by
  [@Sven-Tarras](https://github.com/Sven-Tarras)) is in
  [`contrib/minidlna-cover-art/`](contrib/minidlna-cover-art/).

## Entities

All entities are grouped under a single Home Assistant device per receiver:

- `media_player.*` — one per active zone (the main zone also handles HEOS playback)
- `number.*` — per-channel volume trim, plus audio delay and sleep timer
- `switch.*` — Dynamic EQ, Bluetooth transmitter, Graphic EQ
- `select.*` — Dynamic Volume, Reference Level Offset, MultiEQ, Eco mode, Dialog
  Enhancer, M‑DAX / Audio Restorer, DRC, Bluetooth output, Speaker preset, Sound
  category, Sound mode, Smart/Quick Select
- `button.*` — Refresh Audyssey, Recover audio
- `sensor.*` — Input signal, Active speakers, Audio format, Decoded mode, Video
  input, Video output, HDR, ALLM, QFT, Dirac Live (recent receivers, via the web
  API)

> The advanced audio entities (Dialog Enhancer, M‑DAX, DRC, delay, sleep,
> Bluetooth, Graphic EQ, Speaker preset) are **created only when your receiver
> reports that setting** over its Telnet connection — option lists come from the
> `denonavr` library, nothing is hard-coded — so you only see the controls your
> model actually supports. Keep the **Telnet** option enabled for them to appear.

## Services

### `denon_marantz_avr.get_command`

Send a raw HTTP GET command to the receiver.

```yaml
action: denon_marantz_avr.get_command
target:
  entity_id: media_player.denon_avr
data:
  command: "/goform/formiPhoneAppDirect.xml?SYSTANDBY"
```

### `denon_marantz_avr.set_dynamic_eq`

```yaml
action: denon_marantz_avr.set_dynamic_eq
target:
  entity_id: media_player.denon_avr
data:
  dynamic_eq: true
```

### `denon_marantz_avr.update_audyssey`

```yaml
action: denon_marantz_avr.update_audyssey
target:
  entity_id: media_player.denon_avr
```

## How it works

The integration wraps the [`denonavr`](https://github.com/ol-iver/denonavr)
Python library. A single `DenonAVR` instance is created per config entry and
shared by every platform:

- The **media player** and **channel-volume** entities use the receiver
  directly and receive push updates over Telnet. Everything goes through that
  **single Telnet connection** — the integration never opens a second one
  (receivers only reliably support one Telnet client).
- A lightweight **coordinator** serializes control commands, backing the
  `switch`, `select`, `button` and `sensor` entities. While Telnet is healthy
  it makes no HTTP reads at all (Telnet keeps every setting current).
- The receiver's port-11080 web API (real sound modes, signal/video status) is
  read **gently**: only while the receiver is on, one request at a time, every
  30 s, and it is left alone for 5 minutes if it stops answering.

The *Recover audio* button performs a **soft** power cycle (standby off/on) and
restores the previously selected input. It never cuts electrical power; do not
use it while the receiver is updating its firmware.

See [`docs/ports.md`](docs/ports.md) for the network ports the integration uses
(handy for firewall rules).

## Development

```bash
scripts/setup      # install dependencies
scripts/develop    # run a local Home Assistant with the integration loaded
scripts/lint       # ruff format + check
python -m pytest   # run the unit tests
```

## Credits

This project unifies and builds on the work of several community projects:

- [`foxey/ha-marantz-plus`](https://github.com/foxey/ha-marantz-plus) — media
  player, config flow, channel volume and services base.
- [`cvanvliet/ha-denonavr-controls`](https://github.com/cvanvliet/ha-denonavr-controls) —
  the native Audyssey / Eco `switch` / `select` / `button` controls.
- [`frawau/ha-aiomadeavr`](https://github.com/frawau/ha-aiomadeavr) — the
  real-time Telnet-push approach.
- The [`denonavr`](https://github.com/ol-iver/denonavr) library by
  [@ol-iver](https://github.com/ol-iver).
- Based on the core Home Assistant
  [denonavr](https://www.home-assistant.io/integrations/denonavr) integration.

## Support

If this integration is useful to you, a coffee is always appreciated and helps
keep development going:

<a href="https://buymeacoffee.com/thefab21" target="_blank"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-black.png" alt="Buy Me A Coffee" height="41" width="174"></a>

## License

MIT License — see [LICENSE](LICENSE).

---

**Note:** This is a custom integration and is not officially supported by Home
Assistant, Denon or Marantz.
