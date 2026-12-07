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
