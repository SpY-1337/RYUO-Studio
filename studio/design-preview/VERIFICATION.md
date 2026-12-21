# Desktop preview verification — 17 December 2026

Scope: isolated preview only, developed in the existing `feat/ryuo-studio` worktree. No production UI bundle, Android application, firmware image or USB mapping was changed.

Automated checks: `node --test studio/design-preview/layout-model.test.mjs` passed 6 tests; `python -B -m unittest discover -s studio/design-preview -p 'test_*.py'` passed 3 tests. Both browser modules passed `node --check`. The tests cover confirmed pin geometry, bounds/snapping, resize constraints, free placement diagnostics, draft validation/history and the read-only server boundary, including explicit sample/offline behaviour.

Browser checks used the actual in-app browser and existing Windows sensor service through its verified read-only device port. Observed:

- Dragging Pin 1 moved it from x434.93/y287 to x480/y330; undo restored it.
- Dragging its resize handle changed 256.67×161 to 290×190; undo restored it.
- Exact X entry1500 changed the canvas and produced the fold-boundary warning; undo restored it. Exact width350 also changed the canvas. The initial change-only input handler missed the fill path; input updates plus a blur/change history boundary fixed it and the original steps were rerun successfully.
- Right arrow moved the selected card by one panel pixel. Keyboard tab switching opened and closed the widget library correctly.
- Added Storage capacity using the real drive capacity feed, then removed it.
- Switched scenes and the calibrated folded view. Both render the same edited screen texture. No browser error/warning logs were reported.
- Saved a draft and reloaded; `Draft saved` and the original widget geometry returned. Restored and saved the confirmed default: 14 independent widgets, six pin cards, front60%/bend22%, preview brightness85%.
- At1280×800 the full layout fits without horizontal or vertical scrolling: document1280×800, scene bottom721.69, inspector bottom759.38. The temporary viewport override was reset. The final browser tab remains open in Arrange with live Windows sensors.

Final production readback: revision25; front60, bend22, foldright, yaw56, pitch30, calibrationConfirmedtrue, brightness85. Settings file SHA256 remains `8FAD3E7C1D1F239DA19D97260D99401DA1D29C7CC072322B5F80AD5C8D0E1162`, identical to the pre-preview value. Original GPU collector PID22176/session`96e2eb0c-4ad7-4ec6-85a5-a26cae7e867b` remains live. Original production checkout remains clean.

Stock product restore SHA256 rechecked: `5BF01F21125E8FD75F3DC456967FCF966A9481CBC0BD5C085A785D2D67997EE4`.

Screenshots (actual browser captures, cropped only to omit unused viewport space): `analysis/desktop-redesign/2026-12-17/desktop-editor.jpg` and `folded-preview.jpg` under the owner's project parent. Live preview at`http://127.0.0.1:63308/`, separate from production. Draft storage is scoped to that preview origin; the server exposes no write API.

Linux status: UI/server code uses portable browser APIs and Python standard library, with no external web assets. No native Ubuntu/Mint sensor, USB or per-pin hardware test was performed in this task. See `docs/LINUX-PORTABILITY.md` before planning the production port. Prototype widget layout data is not yet part of the deployed Android renderer or production settings schema.
