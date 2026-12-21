# RYUO Studio 0.8.1 · read-only firmware reports

Adds a separate compatibility inventory for unsupported ASUS builds. At most two fixed ADB queries collect bounded model/build/boot fields and partition sizes. The complete JSON is reviewed before copy/download. Serial numbers and hashes, usernames, paths, locations, credentials, settings, raw output and exception text are excluded. Nothing is uploaded automatically.

The shared Windows/Ubuntu/Mint interface includes a firmware support table and links its instructions to a dedicated GitHub issue form. A report always says installation is not authorized and full image/recovery verification was not run. Collecting it clears any earlier installer receipt. Exact-base fingerprint, full image/protected-partition/layout, backup, recovery and confirmation gates are unchanged. Older/newer/modified bases remain blocked. Linux recovery reboots and writes remain disabled pending native hardware acceptance.

This is a desktop update for Android receiver0.11.0. No firmware flash is needed to gain the report feature; saved layouts and brightness stay outside the application package.

Verification:370 Python tests on Windows and370 under Ubuntu/WSL (18 expected skips each),139 JavaScript tests,43 native policy checks and35 offline product-builder tests (5 platform skips). The actual installed Windows app collected the development cooler's report and downloaded the reviewed JSON while all six currents stayed live. Its saved layout/brightness and stock-restore inputs remained unchanged. Report collection left installation disabled and wrote no firmware. Older/newer/different builds and export privacy failures were tested with synthetic transports; no older build has gained hardware acceptance.

# RYUO Studio 0.8.0 · first public community preview

Adds the guided firmware installer with exact ASUS V1.0.11/build/hash/layout matching, local device selection, verified product/full-super backups, reversible locally reconstructed stock/custom products, userspace-fastboot recovery roundtrip and explicit serial confirmation. Only product is writable; full readback and surrounding hash/layout checks follow. Unsupported older/newer firmware is refused before reboot. The compiled receiver remains Android0.11.0; no kernel, panel, driver or boot-verification change is introduced.

The current user's layout, calibration, brightness, game profiles and private media remain outside the bundle. Original source is MIT; third-party content keeps separate notices. Native Linux physical acceptance and cold-unbrick/interrupted-write recovery are explicitly unverified.

Fresh public-source verification:350Python tests on Windows and350under Ubuntu/WSL, each with18expected skips;135JavaScript tests;43native Windows policy checks;35offline product-builder cases with5platform skips. Source documentation links and every staged file hash were checked. WSL checks are software validation only, not native Linux hardware acceptance.

Actual installed Windows installer checks passed: exact-base validation, verified product/full-super backups, userspace-fastboot return and independent full product readback. Since the reviewed image was already installed, the install action was a verified no-op and wrote no firmware. All six PC readings stayed fresh; the confirmed layout and saved brightness returned. Write/fault behavior was tested with synthetic transport, alongside the previously verified manual stock/custom product transactions. Recovery reboots and firmware writes are disabled in the public Linux build.

# RYUO Studio 0.7.2 release candidate

Missing-media repair adds a queue action for unavailable pictures/videos. Choose an existing library item or import a replacement using Locate file. Matching references in the selected show are replaced together, preserving order, durations, transitions, shuffle and repeat settings. The applied movie remains independent until a newly prepared show is explicitly applied.

Preparation now checks every source before rendering and identifies the affected queue entries. Missing or unreadable media has a useful repair message instead of the old generic managed-media error. Bundled presets are restored from the package rather than replaced with arbitrary files.

Windows and Ubuntu/Mint use the same editor and repair workflow. Windows is provided as a portable x64 ZIP with its private Python runtime. Linux is a portable TAR.GZ with executable launch scripts, requiring the distribution's Python/browser and FFmpeg for imports. Release assembly verifies all input manifest hashes; only listed application payloads are packaged. Per-file and archive checksums are included.

Linux launch scripts are packaged with POSIX line endings even when built from a Windows checkout.

The native Linux read-only acceptance tool now accepts `--expected-brightness` so it can verify an owner's saved setting, including 100%, without changing it. It keeps its legacy 85% default if the option is omitted.

The Windows telemetry/link changes from 0.7.1 remain: independent optional GPU queries, conservative measurement age, fewer ADB health round trips and a bounded read-only timeout retry. Pin sampling, freshness limits, confirmed layouts and saved brightness are unchanged. This desktop release targets the existing Android 0.11.0 dashboard and includes no firmware update.

Native Ubuntu/Linux Mint physical six-pin acquisition, cooler USB, brightness and sleep/replug acceptance remain pending. VM/kernel-stub and shared software checks do not prove physical GPU transport. The supported native reader currently targets the proven ASUS Astral RTX 5090 identity; unrelated GPUs must not be represented as having six measured currents.

Bundled backgrounds retain their existing credits. These are local project release candidates; no public upload is performed by the packager. Personal media/settings are not included.
