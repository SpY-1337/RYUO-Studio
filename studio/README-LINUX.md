# RYUO Studio 0.8.1 on Ubuntu / Linux Mint

The shared Startup control reports Windows login registration as unavailable on Linux. Use the Linux desktop's Startup Applications settings for login launch; Studio does not edit them. Selected-device USB return checks use the shared host recovery code. Physical native Linux acquisition, brightness, sleep and USB acceptance remain pending; Windows or WSL checks are not physical Linux proof.

The native Python backend and standard browser use the same Studio interface, draggable widgets, fold preview and game profiles as Windows. Target Ubuntu24.04 and Linux Mint22; Python3.10+ is required. The isolated Ubuntu24.04 VM verifies software, lifecycle and kernel I2C ABI. Physical GPU, USB and brightness acceptance remains pending. Linux Mint has not had a separate hardware test.

Extract the archive and run:

```sh
./start-studio
```

Install your distribution's Python3 and browser. NVIDIA readings require its installed driver and`nvidia-smi`; optional per-fan RPM uses the installed`libnvidia-ml.so.1`. NVML reports intended RPM, which does not prove a blocked fan is actually spinning. Unavailable measurements stay blank. See [NVIDIA's fan API](https://docs.nvidia.com/deploy/nvml-api/latest/api/group__nvmlDeviceQueries.html).

In Windows Studio, Display settings → Export saved profile copies the confirmed fold, widgets, weather and your saved brightness. Import on first launch only:

```sh
./start-studio --profile /path/to/ryuo-studio-settings.json --gpu-id 00000000:01:00.0
```

`--gpu-id` accepts an NVIDIA index, UUID or PCI address. Prefer a stable UUID/PCI address on multi-GPU systems; replace the example with your card's address. Existing Linux settings are preserved. `--data-dir /path/to/separate/state` uses a separate configuration;`--no-browser` prints the address. State is private to`$XDG_STATE_HOME/ryuo-studio`, otherwise`~/.local/state/ryuo-studio`. Export/import [game profiles](GAME-PROFILES.md) separately.

## Six real pin currents

The native reader currently accepts the proven ASUS Astral RTX5090 PCI identity`10de:2b85 / 1043:89e3`. It prefers an existing`astral12vhpwr` hwmon device under that same PCI GPU, matching all six labelled current/voltage channels. Otherwise it reads only the same card's NVIDIA I2C adapter1, address0x2b/register0x80,24bytes, through SMBus I2C block reads. No forced slave selection, scans, register writes or power-based current estimates are used.

The protocol/hwmon reference is [ksokolowski/astral-hwmon](https://github.com/ksokolowski/astral-hwmon), commit538e6dae. That optional GPL-2.0-only kernel driver is separate and is not bundled. Installation/signing instructions belong upstream. Without hwmon,`i2c-dev` and permission for the specific sensor adapter are needed. Do not grant access to every I2C bus or run Studio as root. Permissions must be checked on the actual native installation.

Read-only diagnostic, without starting Studio or connecting USB:

```sh
python3 -I -B host/run_linux_collector.py --diagnose --gpu-id 00000000:01:00.0
```

Success prints one measured frame with all six identities/raw bytes. Missing hardware, permissions, occupied adapters or invalid readings return UNAVAILABLE and exit2. WSL refuses native-hardware claims. The isolated VM's emulated I2C test proves decoding/ABI behavior; physical GPU parity remains unverified. Acceptance requires all six actual Linux measurements under steady load, including permissions, stale/unplug recovery and conventional sensor identity.

Studio owns its Linux collector and validates PID/session. It never adopts a foreign localhost8765 feed. Stalled readers cannot keep old currents live. CPU/board/fans use labelled hwmon; CPU/memory use procfs; storage uses mounted capacities. Conventional GPU data ages independently. Unlabelled motherboard channels are not assigned to a physical header.

## Optional cooler connection

The installer also offers **Collect read-only report** for older or unknown builds. It reads only model/build/boot information and two partition sizes, with no fastboot, reboot or firmware dump. Review its redacted JSON before sharing it through the [compatibility issue form](../docs/COMPATIBILITY-REPORT.md). This report does not enable recovery or flashing; see the [support table](../docs/FIRMWARE-SUPPORT.md).

This release targets the existing custom Android0.11.0 dashboard for Background Library playback. The ordinary launcher never flashes firmware automatically. The explicit guided firmware installer requires the exact tested ASUS V1.0.11 / 20261114.100507 hashes and layout; other builds are refused. Native Linux flash hardware acceptance is pending; recovery reboots and firmware writes are disabled in this public Linux build. Read-only compatibility checks and preparation remain available. Use the tested Windows route first. Read [firmware installation](../docs/FIRMWARE-INSTALLATION.md). Install Android platform-tools and follow [Google's Ubuntu device permissions guidance](https://developer.android.com/studio/run/device). Select the exact serial:

```sh
./start-studio --device YOUR_COOLER_SERIAL --gpu-id YOUR_GPU_UUID_OR_PCI_ID
```

It checks cm16/serial/app version, owns the read-only Studio mapping and8765 pin mapping, and removes only its own mappings before closing listeners. Existing ports/mappings are preserved; partial startup rolls back only new mappings. Explicit device selection enables stock brightness setting/readback. Without a selected or uniquely detected cm16 cooler, the UI does not connect a display feed. A uniquely identified cooler can be selected automatically; save an explicit selection in the firmware connection panel if several are present. No firmware is written automatically. An unavailable native collector prevents forwarding an unowned pin feed while leaving configuration/firmware checks usable. Keep the verified stock restore available. Shared-engine folder matching reads same-user launch metadata and supports Proton.

An existing exact8765-to-8765 pin mapping is reused without taking ownership. If reboot removes it, Studio creates and owns the replacement; a mapping to a different target remains untouched and reports unavailable. The separate pin feed is required in addition to the Studio scene/settings feed.

While running, Studio monitors its owned mappings and reconnects missing mappings. A changed or foreign mapping is preserved and shown as unavailable. The desktop footer reports the cooler link separately from sensor freshness.

The shared selected-device path also checks Android boot identity/readiness and restores the dashboard/saved brightness during a bounded startup window, including ASUS's later startup changes. It reports **restoring cooler** until verification finishes; later manual changes and unrelated foreground apps are preserved. Studio must remain running. This recovery uses existing ADB APIs and leaves firmware unchanged. Physical Ubuntu/Mint reboot/USB acceptance remains pending separately from Windows device testing and Linux software checks.

## Native hardware acceptance

Run this on native Ubuntu/Mint after setting up the selected NVIDIA driver and ordinary USB permissions:

```sh
python3 host/native_acceptance.py --gpu-id 0000:01:00.0 --device YOUR_COOLER_SERIAL --expected-brightness 100 --output native-hardware-report.json
```

It reads six independently decoded current channels over six acquisition intervals, checks the conventional GPU identity, reports labelled host/storage sensors and reads the selected cm16 cooler's brightness. It never changes USB ownership, brightness, firmware or GPU assignment. PASS requires native six-pin measurements, matching conventional metrics and cooler brightness matching `--expected-brightness` in manual mode. Use your saved percentage; the example checks100% (255/manual0). Omitting the option retains the legacy85% check. The tool never adjusts brightness. Missing device permission/tooling remains visible in the report. WSL/Windows exit with a BLOCKED report and measured=false. A VM without the actual Astral sensor transport cannot prove six-pin support. No GPU passthrough is performed by this tool.

The shared package and receiver can be tested in WSL. Physical native GPU/USB acceptance is still pending; keep Windows display graphics attached. An actual suspend/resume and physical cable replug remain distinct from software clock-jump and mapping-recovery tests.

Saved peaks use the same explicit history fields as Windows and remain separate from session peaks/live currents. CS2/Dota2 use the same Studio integration controls; Dota2 Linux data receipt needs real-game verification and must not be inferred from the Windows result. Valve's tracker has reports of [Dota2 GSI not sending on Linux](https://github.com/ValveSoftware/Dota-2/issues/2333).

## Release verification and upgrades

Verify `sha256sum RYUO-Studio-0.8.0-linux.tar.gz` against the outer SHA256SUMS.txt, extract the full archive, and keep its executable start-studio script. Ubuntu/Mint need Python3.10+, an ordinary browser and, for media import/preparation, FFmpeg/FFprobe. Install dependencies through your distribution; do not run Studio as root. This source package installs no kernel module or USB driver.

Close the old Studio normally before starting an extracted new version. Existing state stays in the same private XDG state directory. Retain the previous compatible archive for desktop rollback; launching it does not restore older settings. Export your saved profile, games and shows before updating, and retain imported media separately. Packages contain application files rather than your personal state. Firmware rollback remains a separate existing procedure.

Backgrounds → Repair replaces a missing picture/video with an existing library item or a newly imported file. Queue order, timing, effects, layout and brightness are retained. Save and Prepare again to update playback. [Release notes](RELEASE-NOTES.md) are included beside this guide.
