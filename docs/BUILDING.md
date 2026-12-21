# Building and testing RYUO Studio

Use Python3.12.10 on Windows for the bundled runtime build, Python3.10+ for Linux, and a current Node.js for the JavaScript tests. Application runtime code uses the standard Python library and installed vendor interfaces.

```sh
python -m unittest discover -s tests -v
python -m unittest discover -s firmware/tests -p test_build_product.py -v
node --test tests/*.test.mjs studio/tests/*.test.js studio/design-preview/layout-model.test.mjs
```

Some platform-specific tests are skipped on the other operating system. A passing VM test does not prove physical Linux sensor/USB access.

## Windows

Install Python3.12.10 from the Python Software Foundation, Microsoft WebView2 Evergreen runtime and .NET Framework4.8. In PowerShell run:

```powershell
./studio/build.ps1 -OutputName 'RYUO Studio 0.8.1'
```

The build verifies the pinned WebView2 package hash and Microsoft signatures, compiles the C# launcher, runs native policy tests and assembles a private Python runtime. It does not install a global Python package, flash a cooler or copy personal AppData. Original firmware components are copied from `studio/ui/firmware`.

## Ubuntu / Linux Mint

```sh
python3 studio/package_linux.py
```

The Linux archive uses the same UI and native source backend. Follow `studio/README-LINUX.md` for drivers, narrowly selected sensor permissions, FFmpeg and optional USB setup. Do not pass an active display GPU to a VM to test it. Native hardware acceptance is a separate physical-boot task.

## Android receiver

Use JDK17, Gradle8.11.1, Android SDK/platform35 and build-tools35.0.0. `build.ps1 -Compact` is the Windows helper; alternatively run `gradle --no-daemon testDebugUnitTest assembleRelease` in `android/` with SDK/JDK paths configured. Generate your own local development signing keystore at the path in `android/app/build.gradle`; no project private key is provided. The helper uses the standard Android development alias/password solely for a locally generated development key.

The published signed APK is the receiver used for the independently reviewed v11 product. A source rebuild is not an interchangeable signed update. Keep Android's normal package identity/signature checks intact.

## Firmware tooling

Read [the installation guide](FIRMWARE-INSTALLATION.md). `firmware/build_product.py` performs offline ext4 preservation checks and writes no device. The v11 wrapper pins the exact stock base and released APK; it preserves all280 OEM entries and filesystem geometry. `firmware/build_delta.py` packages the reversible changed bytes from the reviewed stock/custom products. The GUI reconstructs and verifies the exact product locally, saving complete backups before recovery mode or any write.

Neither full ASUS firmware nor raw game models/archives are required inside this repository. For optional character rendering use your own installed games and the separate tools described in `studio/artwork/README.md`. Runtime users need only the encoded fan videos, not Blender or extraction tools. Observe each content owner's terms.
