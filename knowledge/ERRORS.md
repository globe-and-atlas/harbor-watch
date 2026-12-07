---
generated_by: "Claude Code CLI (claude-opus-5-5)"
timestamp: "2026-12-06"
---
# Errors

Record deterministic errors, root causes, and fixes here.

## 2026-12-06 — Emulator time set lags behind AppMessages

- Error: capture after `ScreenshotCommand._set_time()` + one AppMessage showed the *previous* time;
  the offline frame (time +3 h) duplicated the previous state and the duplicate-frame assert fired.
- Cause: the TimeMessage is applied after a closely following AppMessage redraws the face.
- Fix: sleep ~1.2 s after `_set_time` before sending messages (`set_time()` in
  `execution/capture_native.py`). Graduated-to: `procedural/native_capture.md`.

## 2026-12-06 — Nearest-RGB quantization recoloured muted art

- Error: PIL `quantize(palette=64-colour)` turned grey-teal water purple and night skies teal.
- Cause: the 64-colour palette lacks muted mid-tones; Euclidean RGB picks the wrong hue.
- Fix: Lab distance over single colours and 50/50 checker pairs, after Color 1.3 / Contrast 1.1.
  Graduated-to: `domain/art_pipeline.md`.

## 2026-12-06 — npm rewrote the Clay pin

- `npm install @rebble/clay@1.1.0` wrote `"^1.1.0"` into `watchface/package.json`; reset to `"1.1.0"`.

## 2026-12-06 — Checker dithering read as grain on the watch (0.1.0 review)

- Error: Daniel found the 0.1.0 scenes grainy (fog, snow) and the white time unreadable on white or grey skies.
- Cause: 50/50 checkers for in-between tones plus dense overlays; an offset shadow is not an outline.
- Fix: flat region mapping, sparse overlays, solid black ring outline. Graduated-to: `domain/art_pipeline.md`.

## 2026-12-06 — Aplite capture timed out under heavy machine load

- Error: `aplite: FAILED TimeoutError()` with load average ~130 from other sessions; the other 6 targets passed.
- Cause: aplite boots slowest (PTY serial, 7 s wait) and the per-target alarm ran out; no app fault.
- Fix: alarm raised to 300 s; rerunning `capture_native.py aplite` alone passed. Rerun before concluding failure.

## 2026-12-06 — Live weather gate: rain line misread light snow and short pauses

- Error: live Open-Meteo Moscow (code 71, 0.03 mm/15 min) produced "SNOW ENDS" 8 minutes out; Vancouver
  (rain, one dry quarter-hour, rain again) produced "RAIN ENDS" at the pause.
- Cause: wet = precipitation >= 0.1 mm only; ENDS took the first dry slot.
- Fix: light precipitation counts while the hourly code is precipitating; ENDS needs 30 dry minutes.
  Tests in tests/host/test_weather.js; evidence in release/0.1.3/live-weather-check.json.

## 2026-12-06 — Repebble re-encodes PNG screenshots

- Error: after publishing Harbor Weather 0.1.3, all 28 PNG stills differ in bytes from the staged files;
  12 colour stills also changed 16–586 visible pixels (e.g. 0x555500 became 0x555555, 0x0055AA became
  (10,85,170)). The 7 lead GIFs are byte-identical.
- Cause: the store converts PNG uploads to palette PNGs with fewer colours; GIFs pass through.
- Fix (next release): upload stills as single-frame GIFs on the fixed Pebble palette, as After Hours did.
