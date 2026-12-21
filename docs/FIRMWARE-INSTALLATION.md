# Guided firmware installation

This is an **experimental, narrowly compatible** community installer. Start with the compiled Windows app. Ubuntu/Mint software tests have passed, but native Linux GPU/USB/fastboot hardware acceptance remains pending.

## Exact supported target

- Cooler: **ASUS ROG RYUO IV SLC 360 ARGB**, tested black SLC360 unit, Android model `cm16`.
- ASUS display firmware **V1.0.11**, build `eng.server.20261114.100507`.
- Fingerprint: `rockchip/cm16/cm16:13/TQ3C.230805.001.B2/eng.server.20261114.100507:user/release-keys`.
- Stock product:19,738,624 bytes, SHA-256 `5bf01f21125e8fd75f3dc456967fcf966a9481cbc0bd5c085a785d2d67997ee4`.
- Reviewed community product: SHA-256 `4adfa5d0606f94700a0e6d0e759ccd170e0a617907e4c392f758aff976bb38fe`, original receiver0.11.0.

**The version label alone is insufficient.** Studio also checks all protected partition hashes, complete super hash, both metadata layouts and exact sizes. Older/newer ASUS firmware, different builds bearing the same label, other cooler variants, modified vendor images and other layouts are refused before reboot. A working compatible factory userspace-fastboot interface is required. The installer does not unlock devices or change boot verification. There is no generic compatibility override and no automatic ASUS firmware upgrade.

## Before starting

1. Keep the PC and cooler powered normally, with stable USB. Keep pump/fan power connected throughout.
2. Install Google's [official platform-tools](https://developer.android.com/tools/releases/platform-tools). On Windows, the fastbootd device also needs the unmodified, signed [Google USB driver](https://developer.android.com/studio/run/win-usb). Complete Windows administrator prompts yourself. Studio neither replaces active drivers nor changes Windows security policy.
3. Allow at least3GB of free space for each preparation. Keep the resulting private backup folder outside public repositories/cloud uploads.
4. Run Studio normally. A uniquely detected `cm16` is selected automatically; if necessary open **Display settings → Open firmware installer → Connection & platform tools**, select the cooler/tool paths, save and reopen Studio. Other attached Android devices are not selected automatically.

## Four steps in Studio

For an older or unrecognized build, first use **Collect read-only report** above the installation controls. Review and copy/download its redacted JSON; see the [report guide](COMPATIBILITY-REPORT.md), [support table](FIRMWARE-SUPPORT.md) and the repository's firmware compatibility issue form. This action does not reboot or authorize installation. It clears any earlier installation receipt. Exact-base installation checks remain separate and unchanged.

1. **Check compatibility.** Read-only identity, build, geometry, snapshot and firmware-hash checks. An unsupported firmware report means stop; do not try an image intended for another build. Request separate verification in an issue with the model/build and the error, without posting serials or private backups.
2. Choose **Community dashboard** or **Restore exact ASUS stock product**, then **Back up & prepare**. Studio saves the current full product and2.5GB super image, independently hashes both, verifies their physical relationship and creates the target locally. The reversible delta can recover the exact original stock product from an already reviewed community product. Full vendor firmware is not downloaded from this repository.
3. **Test recovery.** This explicitly reboots the selected cooler into userspace fastbootd, checks its identity/capabilities, and returns to Android without flashing. All original hashes/layouts must still match. Installation remains disabled if this test fails. If Windows cannot see fastbootd, install/check its signed driver, then use **Return to Android** and prepare/test again. Do not unplug an internal motherboard USB header while the PC is powered.
4. Review the selected serial, target, private backup folder and image checksum. Type that serial and choose **Install verified image**. Only the unsuffixed logical `product` is written. Studio then verifies every protected hash, full super, both metadata slots and an independent full product readback. If the exact target is already installed, Studio verifies it without rewriting it.

Installation cannot be cancelled during write/readback. Normal app closing is blocked while an operation runs. A read-only backup can be cancelled. No failed write is automatically retried and no second restore image is automatically written. Save the displayed backup path and `transaction.json`.

## Return and restore

Studio reconnects the reviewed receiver and reapplies the existing PC profile/brightness after returning to Android. Sensor values may be unavailable while the cooler itself reboots; stale readings must not be interpreted as live. Normal GPU collection stays owned by Studio. A stock restore returns to ASUS HomeUI; it does not erase personal Studio profiles or pretend the community receiver is still running.

Working-ADB/fastbootd mode return, same-stock product restore, custom product boot, protected-file preservation and complete readback were verified on the development unit. **Interrupted-write, corrupt/unbootable entry and cold-unbrick recovery are not verified.** This release is not a universal recovery tool. Do not manually flash boot, recovery, vbmeta, super, panel or kernel partitions with these instructions.

## Compiled receiver and source

The firmware download contains the original signed Android APK, reversible product delta, machine-readable manifest and checksums. `firmware/build_delta.py` reproduces the delta from independently reviewed inputs; `firmware/build_background_library_product.py` reproduces the audited product offline using a legitimately obtained exact stock base, the pinned APK and standard ext4 tools. These tools retain the exact-base gates. The compiled patch reconstructs the already tested0.11.0 product; this Studio release does not introduce a new Android kernel or driver.

Build source uses a developer's own local signing key; no private signing key is published. A locally rebuilt APK has its own development signing identity and is not an interchangeable drop-in update for the signed receiver. Standard Android package-signature checks remain in place. The installer accepts only the reviewed release image hashes.
