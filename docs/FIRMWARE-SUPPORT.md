# Firmware support

This table records reviewed combinations, not a promise that similar firmware is interchangeable. It does not configure the installer: the fixed image, protected-partition, build and layout checks remain in code.

| Cooler / firmware | Community status | Installation policy |
| --- | --- | --- |
| Tested black **ASUS ROG RYUO IV SLC 360 ARGB**, Android model `cm16`, **V1.0.11 / 20261114.100507**, exact reviewed stock or community image | Experimental Windows support | Requires the exact full image/partition/layout match, verified private backups, successful recovery test and explicit confirmation. |
| Any older ASUS build | Unverified; project migration and matching stock restoration validation **PENDING** | Flashing blocked. A read-only report may be collected. The documented ASUS workflow and external update report do not authorize Studio installation. |
| Newer ASUS builds | Unverified | Flashing blocked pending separate review and physical acceptance. |
| Same V1.0.11 label with a different fingerprint, partition layout or image hash | Unverified or modified | Flashing blocked. The version label is insufficient. |
| White Edition, non-SLC, other RYUO/RYUJIN or unknown variants | Hardware unverified | Not supported by this release. A `cm16` identity report alone cannot identify the enclosure variant or establish hardware compatibility. |
| Native Ubuntu / Linux Mint | Software implemented; physical GPU/USB/fastboot/sleep/replug acceptance pending | Read-only reports available. Recovery reboots and firmware writes remain disabled. |

The exact tested fingerprint and product hashes are listed in [installation instructions](FIRMWARE-INSTALLATION.md). Older, newer, modified and otherwise unreviewed builds remain blocked; the vendor upgrade evidence does not broaden those checks.

## What a report proves

The [read-only report](COMPATIBILITY-REPORT.md) identifies a build candidate and reads two partition sizes. `reviewed_identity_only` means the model/build/geometry match the reviewed identity. **It is not an installation approval:** firmware image hashes, protected partitions and recovery were not checked by that report. `installationAuthorized` is always `false`.

Report collection clears an earlier installer receipt. The full compatibility check and normal preparation/recovery process must be run again before installing. Editing the exported JSON, this table or an issue cannot grant permission to flash.

## ASUS vendor upgrade evidence

ASUS documents a manual InfoHub firmware update workflow for this exact model. The [ASUS upgrade-path guide](ASUS-UPGRADE-PATH.md) records the official V1.0.11 package reviewed on 21 December 2026, its exact SHA-256 and build, and an external ASUS forum report of V1.0.10 reaching V1.0.11 with the corrected package and InfoHub 0.8.2. That external report is not a project hardware test. **Project migration from older firmware and matching stock restoration validation remain PENDING.** No universal older-firmware path or intermediate-version sequence has been established.

Vendor upgrades stay in ASUS tools, using firmware obtained from the [model-specific support page](https://rog.asus.com/cooling/cpu-liquid-coolers/rog-ryuo/rog-ryuo-iv-slc-360-argb/helpdesk_bios/). Studio does not run an ASUS updater or automatically upgrade or downgrade ASUS firmware. A vendor-updated unit must still pass every exact-base installation check and the existing backup/recovery/confirmation process. Vendor files are not redistributed by this project.

## Supporting another base

1. Collect a reviewed, redacted report and identify the exact cooler variant using the [firmware compatibility issue form](https://github.com/SpY-1337/RYUO-Studio-ROG-RYUO-IV-SLC-360-ARGB/issues/new?template=firmware-compatibility.yml).
2. Obtain the legitimately available, exact ASUS base and review its layout, kernel, drivers and panel settings separately. Private owner backups stay private.
3. Validate installation and matching stock restoration on suitable spare hardware before adding an exact base to the installer. Do not use a working owner's cooler as an assumed downgrade test.
4. Publish the precise build/hash requirements and actual acceptance evidence. A matching model name, VM test or version number cannot substitute for this work.

## Recovery evidence and limits

The development unit passed the new Windows installer's read-only exact-base checks, verified product/full-super backup, userspace-fastboot return and independent product readback. Its target was already installed, so that acceptance run was a no-op. Write/fault branches have synthetic tests alongside earlier manual stock/custom product transactions.

A fresh stock-to-dashboard-to-stock cycle through the new GUI, cold-unbrick and interrupted-write recovery remain **PENDING** physical validation. This release is experimental and is not a universal recovery tool.
