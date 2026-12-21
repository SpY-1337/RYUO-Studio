# ASUS upgrade path

Evidence reviewed on **21 December 2026** for the tested black **ASUS ROG RYUO IV SLC 360 ARGB**. Studio's reviewed base remains **`cm16` / V1.0.11 / build `20261114.100507`**.

| Evidence | Status |
| --- | --- |
| ASUS manual firmware update workflow | Documented by ASUS for this model. |
| Exact official target package | Identified below from ASUS's model-specific listing and package metadata. |
| V1.0.10-to-V1.0.11 update | Reported externally on the ASUS forum using the corrected download and InfoHub 0.8.2; not a project hardware test. |
| Project validation of an older stock build migrating to the reviewed target | **PENDING**. |
| Project validation of matching stock restoration after that migration | **PENDING**. |

The documented vendor workflow and external report do not expand the firmware accepted by Studio.

## ASUS's documented workflow

The [ASUS Q26288 InfoHub Software User Guide](https://dlcdnets.asus.com/pub/ASUS/Accessory/Cooling/ROG_RYUO_IV_SLC_360_ARGB/Q26288_ASUS_InfoHub_SW_EM_WEB.pdf), printed pages 9–11, describes downloading firmware for the exact model and selecting it with **Browse** under **Firmware Version** in InfoHub settings. Selecting the file and **Open** initiates an update; this is not a read-only compatibility check. Follow ASUS's instructions for its updater.

Obtain firmware from the [exact SLC model support page](https://rog.asus.com/cooling/cpu-liquid-coolers/rog-ryuo/rog-ryuo-iv-slc-360-argb/helpdesk_bios/). The [ASUS InfoHub FAQ](https://www.asus.com/support/faq/1055446/) distinguishes firmware downloads from Windows software downloads. Studio does not run the ASUS updater or automatically upgrade or downgrade ASUS firmware. For identification only, use Studio's [read-only compatibility report](COMPATIBILITY-REPORT.md).

## Reviewed official package

On the review date, ASUS's exact-model listing and [first-party firmware metadata](https://rog-bacchus.asus.com/support/webapi/ProductV2/GetPDBIOS?website=global&model=ROG%20RYUO%20IV%20SLC%20360%20ARGB&pdid=0&m1id=0&cpu=&LevelTagId=) identified this package:

| Field | Reviewed value |
| --- | --- |
| Title | ROG RYUO IV Series Firmware File |
| Official download | [ROG_RYUO_IV_Series_Firmware_File.zip](https://dlcdnets.asus.com/pub/ASUS/Accessory/Cooling/ROG_RYUO_IV_SLC_360_ARGB/ROG_RYUO_IV_Series_Firmware_File.zip) |
| Listed version / release date | 1.0.11 / 2026-11-17 |
| Size | 512,245,941 bytes (ASUS listing: 488.45 MB) |
| SHA-256 | `d0ff53e73a6b4bac5d4310ddf9c9f518f497170b51dd265d76b8397c3712134a` |
| Target device / build | `cm16` / `eng.server.20261114.100507` |
| Target fingerprint | `rockchip/cm16/cm16:13/TQ3C.230805.001.B2/eng.server.20261114.100507:user/release-keys` |

The reviewed package hash matches the digest advertised by ASUS. That establishes the package identity, not update acceptance on another starting build. A changed download requires separate review. This project links to ASUS downloads and does not redistribute vendor files.

## External report and remaining limits

The [ASUS forum correction thread](https://rog-forum.asus.com/t5/all-in-one-cooling/rog-ryuo-iv-firmware-v1-0-11-2026-11-17-is-actually-v1-0-10/td-p/1171462) records an earlier download labelled 1.0.11 containing a different build, confirmation of a corrected package, and a subsequent report of reaching V1.0.11 from V1.0.10 using InfoHub 0.8.2. This external report is not project hardware acceptance. A filename or displayed version alone cannot establish the reviewed base.

The examined ASUS manual, release entry and forum thread did not publish a minimum starting firmware version or mandatory intermediate-version sequence. This does not establish that every older build can update directly, or that no intermediate update is required. A vendor rejection requires ASUS clarification; do not force an update.

## Studio's acceptance requirements

Older, newer, modified and otherwise unreviewed builds remain blocked in Studio. After a vendor update, the resulting device must independently pass Studio's full exact fingerprint, image, protected-partition and layout checks, then complete the normal process for verified backups, a recovery test and explicit confirmation. A compatibility report cannot authorize installation.

Project migration and matching stock restoration validation remain **PENDING**. Before claiming a verified migration path, the unmodified ASUS update must be tested on suitable spare stock hardware with the exact starting build and variant recorded, the complete resulting base verified, and matching stock restoration validated.

Native Ubuntu / Linux Mint hardware acceptance remains pending. Linux recovery reboots and firmware writes remain disabled. See [firmware support](FIRMWARE-SUPPORT.md) for the complete support policy and recovery limits.
