# Windows portable setup and updates

Extract the entire `RYUO-Studio-0.7.2-windows-x64.zip` to a permanent folder, then open **RYUO Studio.exe** inside it. Keep its runtime, host, UI and DLL files together. The bundle targets 64-bit Windows with .NET Framework 4.8 and Microsoft Evergreen WebView2. It includes a private Python 3.12.10 runtime and licenses. The Studio launcher is an unsigned local build; Microsoft dependencies retain their original signatures.

FFmpeg and FFprobe must already be available on PATH for importing pictures/videos and preparing shows. Studio reports a missing dependency while retaining the current background. An NVIDIA driver and supported Astral hardware are needed for the six measured pin currents. Other hardware may expose fewer sensors. Cooler streaming requires the compatible custom Android dashboard and existing ADB USB setup; this package includes neither drivers nor firmware and does not install them.

Existing settings remain in `%LOCALAPPDATA%\RYUO Studio`. Installing a package does not import reference-machine geometry or brightness. Export your saved display profile, game profiles and shows from Studio before updating. Those exports do not include imported media; retain your existing local library. Do not merge an application archive into the settings folder.

To update, close Studio normally and extract the new archive into its own folder. Launch the new copy using the existing settings. Only one native Studio instance should run. If **Start with Windows** is enabled, keep the registered app at its permanent path, or turn the option off in the old copy and on in the new copy. Do not move a registered portable folder while its startup entry still points there.

To roll back the desktop app, close Studio normally and launch the retained previous compatible package. The package does not downgrade or replace your configuration. Keep exported settings available for deliberate recovery; do not automatically replay an old backup over newer edits. Firmware restore is a separate existing procedure and is not part of a desktop update.

To verify the downloaded ZIP, compare this result to `SHA256SUMS.txt` supplied with the release:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\RYUO-Studio-0.7.2-windows-x64.zip'
```

In **Backgrounds**, use **Repair** beside a missing item, then choose an existing replacement or locate its file. A replacement changes only that show's draft; Save and Prepare again before applying. Cancelling the picker or import keeps the reference and applied background intact.
