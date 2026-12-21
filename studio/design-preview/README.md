# RYUO Studio desktop design preview

An interactive, isolated design prototype for the owner's ASUS Info Hub inspired direction. This is the reviewable preview requested before replacing the real desktop interface. It has no device-write or production-settings API.

## Design

The screen is the centre of the workspace: a flat arrangement canvas, an optional calibrated folded view, a compact widget library and a property inspector. Graphite surfaces and restrained red selection accents recall Info Hub; the RYUO mark, layout, controls and typography remain our own. The cooler's existing green scene remains distinct from the desktop chrome.

Tokens: ink `#090a0d`, surface `#14151a`, raised `#1c1e24`, divider `#30323b`, signal red `#ed234b`, text `#f2f3f5`. System UI fonts adapt to Windows and Ubuntu/Mint; tabular numerals keep sensor readings steady. Crisp edges, small corner radii and fine rules suit a hardware control application. No external fonts, scripts or network assets are needed.

The default widget geometry follows the confirmed front layout: front 60%, bend 22%, right fold, camera yaw 56° / pitch 30°. Six separately editable pin cards end at x=1238.53, before the x=1344 front boundary. Brightness begins at 85%; changing the preview control only changes the preview. The live layout on the cooler remains unchanged.

## Try it

```text
python studio/design-preview/serve.py
```

Open the printed loopback URL. The default is an independently labelled sample view, useful on either OS without hardware. To read the existing Windows sensor service, first verify its read-only device port using the project's `Get-VerifiedStudioDevicePort` helper, then run:

```text
python studio/design-preview/serve.py --source-port <verified-device-port> --port 63308
```

Only `/api/snapshot` is read from that fixed loopback port. No collectors, ADB mappings, production settings, firmware or USB operations are started. The server accepts no writes. Drafts are saved in this preview's browser local storage. Sample values are labelled, never presented as live.

Drag widgets or their resize handles in **Arrange**. Select a widget to edit exact coordinates, size, title and text scale. Add and remove widgets from the library, change the scene, use undo/redo, or reset to the confirmed default. Arrow keys nudge a selected widget; Shift moves 10 pixels. Delete removes it. A warning reports pin cards crossing the bend or overlapping another pin, without preventing the user's placement. **Folded view** renders the same edited texture using the existing calibrated surface model.

The shared HTML/CSS/ES modules and Python standard-library preview server contain no Windows UI dependency. This preview is not a completed Linux hardware port: native Ubuntu/Mint NVML/hwmon/USB adapters and six real pin channels still need hardware validation, as documented in `docs/LINUX-PORTABILITY.md`.

## Verification

```text
node --test studio/design-preview/layout-model.test.mjs
python -m unittest discover -s studio/design-preview -p "test_*.py"
```

Browser interaction and screenshot checks are recorded separately after visual review. Production Studio 0.1.6 and the installed Android dashboard are not modified by this preview.
