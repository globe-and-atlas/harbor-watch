# Session Log

## Current Session

**Goal:** Build Harbor 0.1.0 from the approved concept through a verified local build with native emulator screenshots. No publishing, upload, push or commit.
**Agent:** Claude Code CLI (claude-opus-5-5)
**Handoff-from:** none
**Handoff-type:** new-project
**Status:** 0.1.3 live; 0.1.4 (GIF stills) staged for upload by the main session

## Handoff — 2026-12-06 (0.1.4 staged, not uploaded)
- **Asked**: stage a screenshot-replacement release; the main session runs the upload.
- **Completed**: version 0.1.4 (no functional change), `dist/Harbor-0.1.4.pbw` sha256
  0c1c2286a22c70df3fa43a49c77799c59a93d433429027ffffaf216e9593f164; full `capture_native.py --all-scenes` 7/7 pass
  (18 states each, reinstall restore), production boot emery + aplite; native frames identical to 0.1.3.
  Stills are now single-frame GIFs on the fixed Pebble palette, asserted pixel-exact to the native captures;
  lead GIFs are byte-identical to the published 0.1.3 ones. Live weather gate rerun via
  `execution/live_weather_gate.py` (5/5 pass, `release/0.1.4/live-weather-check.json`).
  `publish_store.py` takes the update path (POST /api/dashboard/apps/82e6f64c75684c43b08c479a/releases,
  replaceScreenshots=true; guard and receipt in release/0.1.4/). `validate` prints VALID.
- **Upload (main session)**: `/Users/danielbally/.local/share/uv/tools/pebble-tool/bin/python execution/publish_store.py publish`
  then `... publish_store.py verify` (writes release/0.1.4/public-proof.json).
- **Not verified**: the update endpoint has not been exercised by this project; whether replaceScreenshots removes
  the 0.1.3 PNGs is checked only by verify after upload.
- **Verdict**: pending

## Handoff — 2026-12-06 (0.1.3 store release)
- **Asked**: publish Harbor 0.1.3 as a new listing "Harbor Weather" (coordinator relayed Daniel's request).
- **Gate 0**: production `weather.js` run in node against live Open-Meteo for Seattle, London (dry),
  Vancouver (rain), Moscow (snow), Tromso (rain all window). First run found two rain-line errors (see ERRORS);
  fixed, tests added, rebuilt (PBW sha256 8c52ec5e…), full 7-target capture rerun (pass), recommitted 2f269d1;
  gate then passed 5/5 (`release/0.1.3/live-weather-check.json`).
- **Published**: app id 82e6f64c75684c43b08c479a, receipt `release/0.1.3/store-release.json`.
- **Publicly verified** (`release/0.1.3/public-proof.json`): listing visible; title Harbor Weather; version 0.1.3;
  description saved; public PBW bytes equal dist/Harbor-0.1.3.pbw; all 7 galleries have 5 items and lead with the
  GIF; all 7 GIFs byte-identical.
- **Not verified**: the 28 PNG stills are re-encoded by the store (bytes differ; 16 of them pixel-identical, 12
  colour stills have 16–586 recoloured pixels). Not re-uploaded. Fix needs a replacement-screenshot release with
  GIF stills. Also still unverified: phone/Clay path end to end on a real phone, physical watch, battery, Health.
- **Verdict**: pending

## Handoff — 2026-12-06 (0.1.3 revision)
- **Asked**: night fog looked like night-clear; night water black on cloudy/rain/storm; day-storm bolt behind the time.
- **Completed**: night `fog_scene()` rebuilt; `night_water()`; storm skies banded whole and a bolt drawn per group
  (`BOLTS` in prepare_art.py) in colour and B&W. Version 0.1.3. Capture alarm raised to 300 s per target.
- **Commands**: `build.py --skip-art` / `--fixture` (exit 0); `capture_native.py` 6/7 pass, aplite TimeoutError at
  load ~130; `capture_native.py aplite` rerun passed; `--production emery aplite` both draw; `contact_sheet.py`.
- **Observed**: every frame looked at. Storm scenes are natively captured on emery only; on gabbro, chalk, basalt and
  B&W the bolt position was checked on the resource images against the layout's time box, not on the emulator.
- **Evidence kept**: `media/native/before-0.1.1/` and `media/native/before-0.1.2/` (~60 KB each) feed the compare sheets.
- **Verdict**: pending

## Handoff — 2026-12-06 (0.1.2 revision)
- **Asked**: night skies flat black (night cloudy/rain/storm); fog erased the harbor; day-rain sky plain grey.
- **Completed**: `band_sky()` repaints the sky region (from the clear-day composition) in three flat bands by the
  state's own cloud brightness, keeping lightning; `fog_scene()` builds fog from the clear scene of the same phase
  (day: colours pulled 45% toward grey in Lab) plus one mist band over the hills. B&W unchanged. Version 0.1.2.
- **Commands**: `build.py --skip-art` and `--fixture` (exit 0, tests pass); `capture_native.py` 7/7 pass;
  `--production emery aplite` draws; `contact_sheet.py` writes contact-sheet, targets-snow-sheet, fix-0.1.2-compare.
- **Observed**: every frame looked at; time outline reads on all fixed scenes.
- **Evidence kept**: `media/native/before-0.1.1/` (7 emery 0.1.1 frames, ~60 KB) feeds the compare sheet.
- **Not verified**: unchanged from 0.1.0 (phone weather path, Clay on phone, physical watch, battery, real Health).
- **Verdict**: pending

## Handoff — 2026-12-06 (0.1.1 revision)
- **Asked**: Daniel's review of 0.1.0: time illegible on white or grey skies; scenes grainy; harbor unrecognizable in B&W.
- **Completed**: 2 px solid black outline on the time (1 px on the date), all targets; flat region-mapped colour
  scenes with no checker dither and sparse rain/snow; B&W redone as 1-bit woodcut silhouettes; version 0.1.1;
  MM/DD/YYYY and DD/MM/YYYY added to capture.
- **Commands**: `python3 execution/build.py --skip-art` (exit 0, tests pass); `--fixture` (exit 0);
  `capture_native.py` 7/7 pass (emery 18 states, others 9, all distinct; reinstall equals the DD/MM/YYYY frame);
  `capture_native.py --production emery aplite` (both draw); `contact_sheet.py` (both sheets).
- **Observed**: every frame looked at; time legible on all 12 emery scenes and day-snow on all 7 targets.
- **Not verified**: same as 0.1.0 (live Open-Meteo via a phone, Clay page, physical watch, battery, real Health).
  B&W option B (scene dropped for a weather-only layout) was not built because option A reads as a harbor.
- **Verdict**: pending

## Handoff — 2026-12-06 (0.1.0)
- **Completed**: 12 Codex scene images (`assets/art/`), deterministic resource prep, C face + pkjs
  weather (Open-Meteo, location) + Clay 1.1.0 settings, node + host C tests, production PBW
  `dist/Harbor-0.1.0.pbw`, fixture PBW, isolated-QEMU captures on all 7 targets,
  `media/native/contact-sheet.png`.
- **Commands**: `python3 execution/build.py` (exit 0); `python3 execution/build.py --fixture --skip-art` (exit 0);
  `.../pebble-tool/bin/python execution/capture_native.py` (7/7 targets: all states distinct, reinstall restored);
  `... capture_native.py --production emery aplite` (both drew offline frames); `python3 -m pytest -q tests` (1 passed).
- **Verified (observed)**: native frames for day rain, day clear, night clear, day snow, offline (NO WEATHER),
  weather off (weekday), °C + 24 h + YYYY-MM-DD, reinstall restore on emery, gabbro, chalk, basalt,
  diorite, flint, aplite; emery also all 12 scene states + "RAIN AT"; aplite shows no steps; production
  PBW boots on emery and aplite with no phone (offline state, emery steps 0 from emulator Health).
- **Not verified**: live Open-Meteo through a real phone/pkjs (no phone in the isolated QEMU; JS
  parsing covered only by node tests), Clay page on a phone, GPS/location permission flow, physical
  watch, battery cost of 30-minute refresh, real Health step counts, MM/DD/YYYY and DD/MM/YYYY on
  device (only YYYY-MM-DD captured; the others share the same strftime path).
- **Issues found**: B&W scenes (diorite/flint/aplite) read as a coarse impression of the harbor —
  time, forecast and rain line are crisp; Daniel should judge the scene art. Day-rain sky is grey
  with slate-blue cloud bands, darker and flatter than the concept's painted clouds.
- **Left undone**: store listing/screenshots, release, commit of the work tree.
- **Next**: Daniel reviews `media/native/contact-sheet.png` and the per-target frames; then sideload on a
  Time 2 with a phone to watch the live weather path.
- **Verdict**: pending

S.D.G.: serves Daniel's Pebble store line with a weather scene face whose harbor actually changes with the sky over the wearer, and a forecast row and rain line they can act on.
Feynman gap: the phone-side path (geolocation -> Open-Meteo -> AppMessage) has never run end to end; it is inferred from Window Seat's working pattern plus node tests, not observed.

---
## Checkpoint Log

- 2026-12-06 16:21 — commit: chore: initialize project from template
- 2026-12-06 — art generated and inspected; resources prepared; production + fixture builds; 7/7 native captures pass
- 2026-12-06 19:49 — commit: feat: Harbor 0.1.3 weather scene watchface for all seven Pebble targets | README.md,assets/art/day-cloudy.png,assets/art/day-fog.png,assets/art/day-rain.png,assets/art/day-snow.png
- 2026-12-06 20:02 — commit: fix: rain line holds through light snow and short pauses; add Harbor Weather store media and publish script | execution/capture_native.py,execution/prepare_store_media.py,execution/publish_store.py,media/description.txt,media/native/aplite_day-cloudy.png
- 2026-12-06 20:04 — commit: release: Harbor Weather 0.1.3 published; receipt and public proof | execution/publish_store.py,knowledge/ERRORS.md,knowledge/SESSION.md,knowledge/procedural/native_capture.md,release/0.1.3/public-proof.json
- 2026-12-06 21:21 — commit: release: stage Harbor 0.1.4 with exact-palette GIF stills for the existing listing | execution/live_weather_gate.py,execution/prepare_store_media.py,execution/publish_store.py,knowledge/SESSION.md,media/release-notes.txt

- 2026-12-06 21:23 — commit: release: publish Harbor Weather 0.1.4 screenshot update | knowledge/SESSION.md,release/0.1.4/public-proof.json,release/0.1.4/store-release.json
## 2026-12-06 — Harbor Weather 0.1.4 published
Status: screenshot-replacement update live at https://apps.repebble.com/82e6f64c75684c43b08c479a. Public version 0.1.4; PBW and description exact; all 35 gallery files (GIF stills) byte-identical, so the 0.1.3 PNG re-encoding is gone. Proof: release/0.1.4/public-proof.json.
