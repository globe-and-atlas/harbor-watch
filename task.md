---
generated_by: "Claude Code CLI (claude-opus-5-5)"
timestamp: "2026-12-06"
---
# Harbor 0.1.3

Objective: a weather watchface showing a fishing harbor whose scene follows the real weather and
time of day, with a six-hour forecast row and a rain line. Local build and native verification only;
no publishing, upload or push.

Execution: Codex image generation, `execution/prepare_art.py`, Pebble SDK 4.33.1, `execution/build.py`,
`execution/capture_native.py`.
Output: `dist/Harbor-0.1.0.pbw`, `media/native/*.png`, `media/native/contact-sheet.png`.

## Art
- [x] A master harbor scene exists in `assets/art/`.
- [x] Each day weather state (clear, cloudy, rain, snow, fog, storm) has a source image.
- [x] Each night weather state (clear, cloudy, rain, snow, fog, storm) has a source image.
- [x] Every generated image was inspected.
- [x] `execution/prepare_art.py` writes resources quantized to the 64-color palette.
- [x] Black-and-white targets receive dithered 1-bit resources.

## Weather data
- [x] pkjs requests current temperature, weather code and is_day from Open-Meteo.
- [x] pkjs sends six hourly temperatures.
- [x] pkjs sends six hourly condition icons.
- [x] Rain line reads "RAIN ENDS hh:mm" when rain is falling now.
- [x] Rain line reads "RAIN AT hh:mm" when rain starts within six hours.
- [x] Rain line reads "DRY 6H" when no rain is expected.
- [x] A malformed payload produces no message.
- [x] Weather refreshes every 30 minutes.
- [x] Weather older than 2 hours shows "NO WEATHER".
- [x] Weather Off in settings shows no forecast numbers.

## Watch
- [x] Day/night follows is_day when weather is present.
- [x] Day/night follows local hour when weather is absent.
- [x] Steps show on Health platforms when enabled.
- [x] Steps are hidden on aplite.
- [x] Settings offer °F and °C.
- [x] Settings offer 12h and 24h.
- [x] Settings offer Date Off, YYYY-MM-DD, MM/DD/YYYY and DD/MM/YYYY.
- [x] Settings offer Steps on/off.
- [x] Settings offer Weather on/off.
- [x] Settings survive reinstall.

## Build and verification
- [x] Node weather tests pass.
- [x] Host C tests pass.
- [x] Production build contains no fixture symbols.
- [x] `dist/Harbor-0.1.0.pbw` exists.
- [x] emery native frames are captured for the required states.
- [x] gabbro native frames are captured, or the target is held with a reason.
- [x] chalk native frames are captured, or the target is held with a reason.
- [x] basalt native frames are captured, or the target is held with a reason.
- [x] diorite native frames are captured, or the target is held with a reason.
- [x] flint native frames are captured, or the target is held with a reason.
- [x] aplite native frames are captured, or the target is held with a reason.
- [x] Contact sheet places Time 2 states beside the concept.
- [x] `knowledge/SESSION.md` records the handoff.

## 0.1.1 revision (Daniel's review of 0.1.0)
- [x] The time has a solid 2 px black outline on every target.
- [x] The time reads on all 12 emery scenes (contact sheet inspected).
- [x] The time reads in day-snow on all 7 targets (`media/native/targets-snow-sheet.png`).
- [x] Colour scenes use solid palette colours with no checker dithering.
- [x] Rain and snow overlays are sparse.
- [x] B&W scenes are bold 1-bit silhouettes with a checker only on stone, slate and night clouds.
- [x] MM/DD/YYYY is captured on all 7 targets.
- [x] DD/MM/YYYY is captured on all 7 targets.
- [x] `dist/Harbor-0.1.1.pbw` exists.
- [x] Native capture passes on all 7 targets with distinct states and reinstall restore.

## 0.1.2 revision (colour scenes)
- [x] Night-cloudy sky uses dark blue bands (0x000055 / 0x0000AA / 0x555555).
- [x] Night-rain sky uses dark blue bands.
- [x] Night-storm sky uses dark blue bands with its lightning kept.
- [x] Day fog shows the lighthouse, boats, cottages and quay at reduced contrast.
- [x] Night fog shows the harbor under a grey mist band.
- [x] Day-rain sky uses slate bands (0x555555 / 0x5555AA / 0xAAAAAA).
- [x] Day-storm sky uses navy/grey/slate bands with its lightning kept.
- [x] `dist/Harbor-0.1.2.pbw` exists; the 0.1.1 PBW is deleted.
- [x] Native capture passes on all 7 targets.
- [x] `media/native/fix-0.1.2-compare.png` shows 0.1.1 above 0.1.2 for the seven scenes.

## 0.1.3 revision
- [x] Night fog has no moon or stars.
- [x] Night fog has grey/slate mist bands across the hills and the water.
- [x] Night fog dims the distant cottages, far quay and lighthouse body.
- [x] Night fog water contains no purple.
- [x] Night-cloudy water is navy, not black.
- [x] Night-rain water is navy, not black.
- [x] Night-storm water is navy, not black.
- [x] The day-storm bolt is drawn clear of the time digits on emery (native frame).
- [x] The night-storm bolt is drawn clear of the time digits on emery (native frame).
- [x] `dist/Harbor-0.1.3.pbw` exists; the 0.1.2 PBW is deleted.
- [x] Native capture passes on all 7 targets (aplite on a rerun after a load timeout).
- [x] `media/native/fix-0.1.3-compare.png` shows 0.1.2 above 0.1.3 for the six scenes.

## 0.1.4 screenshot-replacement release (staged)
- [x] Version is 0.1.4 with no functional change.
- [x] Full 7-target native capture passes from the 0.1.4 build.
- [x] Every store still is a single-frame GIF.
- [x] Every GIF still decodes to the native capture's exact pixels.
- [x] `publish_store.py` posts to the existing listing's releases endpoint with replaceScreenshots=true.
- [x] `publish_store.py validate` prints VALID.
- [ ] Upload (main session).
- [ ] Public verify of 0.1.4.

## Progress Log

### 2026-12-06 16:21 — Bootstrap
- Project scaffold created from `project-template` (workflow-python, repebble, pebble-native, data, heavy, local .tmp).

### 2026-12-06 — Build and verification
- Art: master + 11 variants (night-snow regenerated once); nothing folded.
- `python3 execution/build.py` -> dist/Harbor-0.1.0.pbw; node + host C tests pass.
- capture_native.py: 7/7 targets pass (distinct states, reinstall restore); all targets kept.
- Not verified: live Open-Meteo on a phone, physical watch, battery.

### 2026-12-06 — 0.1.1 revision
- Time/date: solid black outline (2 px time, 1 px date) replaces the offset shadow.
- Art: region-mapped flat colours (cluster -> one Pebble colour, island merge), no checkers; sparse overlays.
- B&W: woodcut silhouettes from the clear-day scene, weather only in the sky. Option B (no scene) not built.
- Captures: 7/7 targets pass incl. MM/DD/YYYY and DD/MM/YYYY; contact sheet + targets-snow-sheet regenerated.

### 2026-12-06 — 0.1.2 revision
- Sky banding for night cloudy/rain/storm and day rain/storm; fog rebuilt from the clear scene of the same phase.
- 7/7 capture pass; contact sheet, snow sheet and before/after sheet regenerated.

### 2026-12-06 — 0.1.3 revision
- Night fog rebuilt (restricted palette, bands, dimmed distance); night water navy; drawn bolts per group.
- Capture: 6/7 first pass, aplite TimeoutError under load ~130; aplite rerun passed. Production boot emery + aplite.
