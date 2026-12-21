# Original Valve character backgrounds

This build-only pipeline renders the user's installed game models and textures into 27 silent VP9 movies. Each movie is 2240 x 1080, 30 fps and 12 seconds long. Original models, extracted textures and Blender scenes stay in local analysis. Only validated encoded movies enter the PC distributions.

The cooler streams encoded movies from the PC. Blender, SourceIO and Source2 Viewer are not runtime dependencies on Windows, Ubuntu or Linux Mint.

## Inputs and build

Use the locally pinned Blender 4.5.18 LTS, SourceIO 6.1.0 and Source2 Viewer 21.2 under the analysis `tools` directory, plus FFmpeg/FFprobe on PATH. `characters.json` records the installed game directory, original model and scene for every title. Its optional cast lists each actor's original model, role, action, placement, skin and equipment. Counter-Strike scenes include CT/T teams; Left4Dead includes two survivors, common infected and a Hunter. Source formats and original input hashes appear in each title's `provenance.json`.

From the software checkout:

```text
python studio/artwork/build_characters.py --common "<Steam common>" --tools "<analysis>/tools" --output "<analysis>/candidates" --settings "<analysis>/review-settings.json" --slug portal --movie
python studio/artwork/batch_character_movies.py --common "<Steam common>" --tools "<analysis>/tools" --output "<analysis>/candidates" --settings "<analysis>/review-settings.json" --jobs 2
```

Copy the user's current settings into `review-settings.json`; do not edit the canonical Studio settings for artwork review. The confirmed right fold uses 60% front, 22% bend, 56-degree angle and 30-degree pitch. Six critical pin widgets stay inside the front, and brightness remains 85%.

Every new build gets a unique workspace inside the title's `cache` directory. Missing original textures or models fail the build. A movie is kept only when its completion record matches the current recipe, source/tool/script fingerprints, calibration and output hashes. `--force` creates fresh exports, textures and frames. Old movies without a verified completion record are rebuilt; their existence alone is insufficient.

`provenance.json` distinguishes original skeletal animation from authored rig motion. Supported Source1 clips are decoded selectively alongside GoldSrc/Source2 actions. Actors independently sample forward locomotion cycles with a closing blend. Inverted, incompatible and motionless actions are rejected. Unsupported rigs receive labelled full-body gait with opposing arms/legs; cores follow a hover arc with tilt, eye tracking and eyelids. Authored patrol movement is reported separately from native actions. Original equipment uses tracked game assets and follows the character's hands. Empty unsupported weapon poses are rejected in visual review.

Every build samples each real skeleton across the loop and checks pose closure. Action-scene acceptance additionally requires leg articulation beyond eight degrees and skeleton-relative limb travel; a sliding fixed pose cannot pass. `castEvidence` records actor identity, original action or authored fallback, joint rotation, limb travel, stage translation and loop error. Feet follow the floor while the cast travels through the curved stage. Cores retain hover motion. These checks are independent of particles and decoder progress.

Equipped scenes require an original weapon for every combatant. Infected, Fisherman, Hunter and the cores remain unarmed. Matching game bind bones retain the authored grip; layered locomotion can use an original armed upper body or a labelled shoulder/elbow pose with fitted fingers. Weapons are excluded from character-height and foot measurements. Source2 helper shapes and duplicate legacy weapon meshes are excluded from geometry/contact checks.

Acceptance also requires 73 sampled hand-contact/loop checks and five occlusion-aware visibility renders per weapon. Diagnostic masks restore exact material slots, object skin overrides and polygon assignments before colour rendering. The VTF cache uses a bounded analysis path to avoid Win32 path truncation. Inspect the colour previews as well: a passing contact or decoder check alone cannot establish a convincing pose.

`--stills` on the batch runner produces pose candidates. `--exclude portal-2` leaves the owner's approved Portal2 untouched. Retained approved movies must be checked against their original receipt and shipping hash explicitly; do not mark them as rebuilt with a new script fingerprint. The scene verification helper in `analysis/valve-action-ensembles/2026-12-19/` performs this separate retained-artwork check.

TF2 uses `bip_hip_L/R` rather than the other engines' thigh names. Its action gate requires both hips to move, as well as measured knee/foot motion. The final library helper can retain other titles against their exact archived renderer source when this TF2-only correction changes the script hash. It reconstructs the original fingerprint from the pinned source snapshot and leaves the original completion record intact; TF2 is excluded from that reuse.

## PC review

Start the normal Studio app first and identify its current desktop URL in `%LOCALAPPDATA%/RYUO Studio/active.json` on Windows. Use its read-only snapshot endpoint:

```text
python studio/artwork/preview_gallery.py --output "<analysis>/candidates" --settings "<analysis>/review-settings.json" --source "http://127.0.0.1:<StudioPort>/api/snapshot" --port 63979
```

Open `http://127.0.0.1:63979/`. Select each game, switch between **Your seated view** and **Panel texture**, toggle sensors and pause/play the movie. The gallery uses the production custom widget painter, including saved positions, sizes and text scales. Live, stale, unavailable and simulated telemetry are distinguished explicitly.

The background follows the horizontal perspective of the physical curve, with each column fitted vertically so character faces and feet remain inside the sloping panel edges. Sensor text is composed afterwards and stays unwarped. The gallery never writes Studio settings, changes game profiles, maps an ADB port or sends artwork to the cooler. Keep it on the PC for visual review before production routing or deployment.

Before accepting a movie, verify its source identity and textures, inspect the character's bodygroups/pose/materials, decode the complete stream, confirm the expected dimensions/frame count and inspect its loop boundary. Completion records detect later changes but do not replace visual review.

The equipped revision ships 23 corrected movies with 32 equipped original characters, retaining four unarmed movies including approved Portal 2 exactly. Forty artwork tests, all 27 encoded clips/routes, hand-contact/visibility/colour checks and all 27 real game entry/default-return pairs passed across the six-game equipped-media batch and 21 further games on 20 December. All 54 accepted checks keep six fresh front pin readings and 85% brightness, and every exit restores the exact confirmed default. Half-Life 2 is complete, with the owner-approved local configuration preserved and Steam Cloud up to date. See [hardware acceptance and its scope](HARDWARE-ACCEPTANCE.md).

The preceding collection's 27-title functional acceptance is retained separately. Those earlier checks did not establish acceptable weapon poses, and are not reported as 27 fresh launches of the equipped revision. Original material slots/skins, texture paths, actual hand contact and colour review must still pass alongside decoder/profile checks.

The corrected equipped revision also completed a separate uninterrupted sixty-minute mixed offline CS2/L4D2/TF2 endurance run on 20 December. All six front currents, advancing native backgrounds, 85% brightness and all three exact default returns passed. One recovered ASUS system-source sample and measured bridge memory growth remain documented follow-ups; see [hardware acceptance](HARDWARE-ACCEPTANCE.md).
