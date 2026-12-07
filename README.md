# Harbor (Pebble watchface) — 0.1.3, local build only

A fishing harbor that follows the real weather and time of day, with a six-slot forecast, a rain
line and steps. Targets: emery, gabbro, chalk, basalt, diorite, flint, aplite.

- Watchface source: `watchface/` (C in `src/c/`, Open-Meteo + Clay settings in `src/pkjs/`)
- Art source: `assets/art/` (Codex image generation) -> `execution/prepare_art.py`
- Build: `python3 execution/build.py` -> `dist/Harbor-0.1.3.pbw`
- Native evidence: `media/native/` (`contact-sheet.png` = concept beside Time 2 states)
- Knowledge: `knowledge/INDEX.md`

Time font: Archivo Black, SIL OFL 1.1 (`licenses/ArchivoBlack-OFL.txt`).
