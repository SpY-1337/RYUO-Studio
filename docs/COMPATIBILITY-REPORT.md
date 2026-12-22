# Share a read-only compatibility report

Studio0.8.1 adds a report for owners whose firmware is not supported by the installer. It runs at most two fixed ADB queries against the selected cooler: model/build/boot state and product/super partition sizes. It does not run fastboot, reboot, dump firmware images, read profiles or change the cooler.

## Collect and review

1. Open **Display settings → Open firmware installer**. Check the selected cooler under **Connection & platform tools**.
2. Choose **Collect read-only report**. Older builds can be identified even though they remain blocked by the installer.
3. Open **Review redacted JSON** and inspect the entire report. Only bounded model, version, build timestamp, partition sizes and fixed status fields are exported. Unexpected values become unavailable instead of being copied verbatim.
4. Check **I have reviewed this report before sharing it**, then **Copy JSON** or **Download JSON**. The filename is always `ryuo-compatibility-report.json`. If clipboard permission is unavailable, select the text inside the read-only report field and copy it normally, or download the file.
5. Open the repository's [Firmware compatibility (read-only) issue form](https://github.com/SpY-1337/RYUO-Studio-ROG-RYUO-IV-SLC-360-ARGB/issues/new?template=firmware-compatibility.yml), identify the cooler variant/OS and paste only the reviewed JSON. Studio does not submit an issue or upload the report.

The report excludes serials and serial hashes, usernames, hostnames, local paths, network addresses, weather/location, settings, game-integration credentials, logs, raw device output and exception text. It contains no report UUID or collection timestamp. Review still matters before you post anything publicly. Do not paste the surrounding installer status, which includes the selected serial and private backup path.

## Status meanings

| Assessment | Meaning |
| --- | --- |
| `reviewed_identity_only` | Model, exact build identity and partition sizes match the reviewed candidate. Full image/partition hashes and recovery have **not** been checked. |
| `unverified_firmware` | Older, newer or different build identity. Flashing remains blocked. |
| `unverified_geometry` | Build identity matches, but partition sizes differ or could not be read. |
| `unrecognized_model` | The selected device is not the expected `cm16`; partition queries are skipped. Its raw model name is not exported. |
| `android_not_ready` | Android boot is not complete; partition queries are skipped. |
| `unavailable` | Identification failed or returned an unexpected response. Raw error text is not exported. |

`firmwareImageVerification` and `recoveryVerification` remain `not_run`; `installationAuthorized` is always `false`. Collecting a report clears any previous installation receipt. To install on a supported base, start the separate full compatibility check and backup/recovery sequence again.

See the [firmware support table](FIRMWARE-SUPPORT.md) and [installation instructions](FIRMWARE-INSTALLATION.md). Native Ubuntu/Mint recovery reboots and writes remain disabled pending physical hardware acceptance. The report does not identify a White Edition or other unverified enclosure variant merely because it reports `cm16`.

## Synthetic older-build example

This is an illustrative fixture, not evidence that this older build was tested on hardware:

```json
{
  "format": "ryuo-compatibility-report",
  "schemaVersion": 1,
  "studioVersion": "0.8.1",
  "platform": "windows",
  "androidModel": "cm16",
  "asusFirmwareVersion": "V1.0.9",
  "firmwareBuildTimestamp": "20251001.120000",
  "buildIdentity": "different",
  "androidBoot": "ready",
  "productBytes": 19738624,
  "superBytes": 2516582400,
  "geometry": "reviewed",
  "assessment": "unverified_firmware",
  "firmwareImageVerification": "not_run",
  "recoveryVerification": "not_run",
  "installationAuthorized": false,
  "personalDetailsIncluded": false
}
```
