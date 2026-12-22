# RYUO Studio - ASUS ROG RYUO IV SLC 360 ARGB

**A community dashboard for the ASUS ROG RYUO IV SLC 360 ARGB curved cooler display.**

I started this project because I wanted to see all six **GPU connector pin currents** on my CPU cooler's screen. That small idea grew into a configurable dashboard, animated background library and desktop editor.

I love ASUS hardware. This curved display has enormous potential, and I wanted more freedom than the stock software made available. RYUO Studio is my attempt to explore that potential with the community: open source, customizable and built around the real shape of the screen.

**Independent community project. Experimental first public release. Not an ASUS product or endorsement.**

[Download compiled apps and firmware components](https://github.com/SpY-1337/RYUO-Studio-ROG-RYUO-IV-SLC-360-ARGB/releases) · [Firmware compatibility and installation](docs/FIRMWARE-INSTALLATION.md) · [MIT licence](LICENSE) · [Third-party notices](THIRD_PARTY.md)

## What it does

- **All six live GPU pin currents**, individual voltages/session peaks and configurable current-sharing diagnostics. Unsupported or stale sensors show their state rather than made-up values.
- **Six grouped pin styles:** current cards, current rails, connector view, instrument dials, power columns and thermal map. Move and resize the whole six-pin group.
- **Drag, drop and resize individual widgets** for available CPU/GPU/board temperatures, power, clocks, load, fan/pump speeds, memory and storage data. Availability depends on the hardware and source provider.
- **Folded preview and calibration:** adjust front width, curve, side and seated viewing angle; keep critical readings on the visible front while artwork uses the wraparound area.
- **Brightness control**, saved layouts, profile export and automatic dashboard/brightness restoration after startup, cooler reboot and USB reconnection.
- **Local weather** with editable location, unit choice and animated clouds, sun, rain, snow and storms.
- **Game profiles** with exact-process detection, automatic background/layout changes and return to your saved default. Create profiles for your own games and video backgrounds. Optional supported game-statistics integrations are separate from sensor monitoring.
- **Animated Valve fan-video backgrounds**, including Portal/Portal2, Half-Life, Counter-Strike, Team Fortress, Left4Dead and more. Characters animate, equipped scenes include their weapons, and perspective is composed for the curved display. These fan videos have separate noncommercial terms.
- **Stream backgrounds from the PC** instead of filling the cooler with a large media library. Sensor text is composed separately so it stays readable.
- **Background Library:**30 original animated presets, user video playlists, shuffled photo slideshows, transitions, missing-media repair and a bounded local media cache.
- **After-hours display:** digital/analogue clocks, date, configurable screen-off mode and a cached animated mascot when the PC is off and USB standby power remains available. PC time synchronization and offline choices are configurable.
- **Backup-first firmware installer** inside Studio, with strict base checks, recovery testing, explicit confirmation, stock-product reconstruction and full readback verification.
- **Read-only compatibility reports** with a complete JSON preview and redacted copy/download. Identify an older build without rebooting or enabling flashing; review the [support table](docs/FIRMWARE-SUPPORT.md) and [report guide](docs/COMPATIBILITY-REPORT.md) before opening a firmware compatibility issue.

## Compatibility — read before installing

| Component | Verified / intended support |
| --- | --- |
| Cooler | **ASUS ROG RYUO IV SLC 360 ARGB**, black SLC360 development unit. Other RYUO/RYUJIN models, non-SLC units and White Edition have not been verified. |
| Firmware | **Exact ASUS V1.0.11 / 20261114.100507** base, matching hashes and partition layout. Older/newer/different firmware is refused. See the installation guide. |
| Six-pin GPU readings | **ASUS ROG Astral RTX5090**, tested PCI identity `10de:2b85 / 1043:89e3`. Other GPU models are not claimed to expose these six channels. |
| Windows | Tested Windows x64 desktop app, private bundled Python runtime, installed NVIDIA driver. CPU/board/pump readings currently use ASUS InfoHub's available state log plus Windows sources; InfoHub remains needed for those channels. |
| Ubuntu / Linux Mint | Native Linux package and shared Studio interface implemented; software/VM tests passed. **Physical native GPU/USB/fastboot/sleep/reconnect acceptance is pending. Recovery reboots and firmware writes are disabled in this Linux preview.** WSL/VM results are not hardware verification. |

Pin imbalance indicators are diagnostic observations, not certified electrical protection. Studio does not automatically shut down the machine or replace motherboard pump/fan control.

## On the real cooler

These owner-recorded GIFs show the **ASUS ROG RYUO IV SLC 360 ARGB** in use. They are silent, looping excerpts at normal speed, with loading waits and camera pans shortened. Weather location details are blurred for privacy; sensor values are the readings captured in the recording.

**Changing backgrounds** — Studio's folded preview, followed by animated background changes on the actual curved display. The six-pin group stays on the front.

![Studio preview and background changes on the real cooler, with weather location blurred](docs/images/background-changing-demo.gif)

**Automatic game profiles** — launching Team Fortress 2 and Portal 2 in Steam, followed by their animated cooler backgrounds with the six-pin dashboard still visible.

![Team Fortress 2 and Portal 2 launches and their cooler profiles, with weather location blurred](docs/images/game-profile-switching-demo.gif)

## A look at Studio

Preview images use **simulated data** and an illustrative profile. They do not contain an owner's live device identifiers or weather location.

![Studio editor and folded preview](docs/images/studio-overview.png)
![Game profiles and automatic switching controls](docs/images/game-profiles.png)
![Background Library presets, playlists and slideshows](docs/images/background-library.png)
![Guided installer with exact ASUS firmware compatibility](docs/images/firmware-installer.png)

## Getting started

1. Download the release for your platform and verify `SHA256SUMS.txt`. Extract the entire folder; keep the runtime/UI files together. The Windows application is unsigned by this community project; included third-party components retain their vendor signatures/licences.
2. On Windows, launch `RYUO Studio.exe`. On Ubuntu/Mint, install the documented prerequisites and run `./start-studio` from the extracted Linux package. See [Linux setup](studio/README-LINUX.md).
3. Review the **exact cooler/firmware compatibility** above. Use **Display settings → Open firmware installer**; first run the read-only compatibility check. If your base differs, stop and request separate verification. Never assume a matching product name alone is enough.
4. Configure your sensors, brightness, front/curve boundaries and game/media profiles. Inspect the folded preview, apply the profile and confirm the calibration from your normal seat.

Personal settings, location, game-integration credentials, imported media and firmware backups are kept outside the installation. They are not part of this repository or the downloads. Do not post your private AppData/configuration folder or full device backups in an issue.

## Source and contributions

`host/` contains Windows/Linux collection, the local service, firmware installer and persistence. `studio/ui/` is the shared editor/renderer; `studio/native/` is the Windows launcher. `android/` contains the original receiver. `firmware/` contains offline image/delta tooling. `studio/artwork/` holds original shader and character-film tooling; the latter uses separately installed, legitimately owned games and local render tools. No extracted game archives/models/textures are supplied.

See [building and testing](docs/BUILDING.md). Reports of additional firmware versions should use the [read-only report guide and compatibility issue form](docs/COMPATIBILITY-REPORT.md), without flashing a guessed image. Review the export and identify the exact cooler variant and platform; do not post raw installer output or private settings. Contributions for native Linux acceptance, more source providers and accessible widget designs are welcome.

Our original code is **MIT**. Original procedural art, third-party runtimes, NASA imagery and rendered game-character fan videos are documented in [third-party notices](THIRD_PARTY.md); the MIT licence does not grant rights to other owners' characters, trademarks or firmware.
