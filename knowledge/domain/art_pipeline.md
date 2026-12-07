---
generated_by: "Claude Code CLI (claude-opus-5-5)"
timestamp: "2026-12-06"
---
# Harbor art pipeline

- Sources: `assets/art/master-day-clear.png` (1448×1086, Codex, concept as `--ref`) and 11
  variants generated with the master as `--ref` (`assets/art/generate_variants.sh` holds the exact
  prompts). `night-snow` was regenerated once from `night-clear` as `--ref` because the first
  version drifted (daylight teal water, dense speckle).
- Codex `--ref` edits stayed pixel-aligned with the master across all 11 variants.
- `execution/prepare_art.py` (run with the workspace `.venv`, needs numpy + Pillow) crops a
  per-target window (bottom edge y=1040, centred), resizes, and:
  - colour: Color 1.3, Contrast 1.1; day rain/storm sky (neutral run from the top edge) banded
    and cooled toward slate blue; then each colour maps to the Lab-nearest Pebble colour or a
    50/50 checker of two (penalty 3 + 0.12 × pair spread). Nearest-RGB was wrong (see ERRORS).
  - B&W: five tones (0/25/50/75/100 % white) by colour role: red -> black, yellow -> white,
    green ≤ 50 %, bright day sky -> white, water ≤ 25 %, night navy -> black. Luminance-only
    Bayer dithering turned the boats, water and hills into one grey.
  - rain streaks / snowflakes drawn at native size with a seeded RNG (deterministic bytes).
- Scene sizes: emery 200×158, gabbro 260×178, chalk 180×116, basalt and B&W 144×108.
- Resource pack sizes 0.1.0: emery 63,879 B; gabbro 85,329; chalk 48,399; basalt 38,878;
  diorite/flint 15,666; aplite 29,939 (B&W stored as raw 1-bit `bitmap`). Far under budget.

## 0.1.1 (2026-12-06) — supersedes the colour and B&W steps above

- Colour: edge-aware flatten (normalized blur over non-edge pixels; edge threshold 18, or 90 for
  rain/storm/night-snow to drop generated streaks) -> 24-cluster median cut -> each cluster
  saturation x1.35 -> Lab-nearest Pebble colour with lightness weight 1.8, chroma 1.3 -> merge flat
  islands under 1% of the frame (scipy). No checkers: on the watch they read as grain.
  Equal Lab weights flipped night navy (0,26,73) to bright cobalt; lightness weight fixes it.
  Cooling the day-storm sky produced purple/cobalt blotches, so no sky tint is applied.
- Overlays: rain 1 streak per 380 px (storm 280), snow flakes 1 per 420 px (night and B&W only;
  day snow keeps the illustrated flakes).
- B&W: ground silhouettes always from the clear-day scene (pixel-aligned with every variant),
  sky and snow cover from the state; white ridge line when the sky is black; fog as sparse lines.
- Time legibility: solid black ring outline in C (2 px time, 1 px date), not an offset shadow.
- Resource packs 0.1.1: emery 38,348 B; gabbro 50,299; chalk 29,849; basalt 24,701;
  diorite/flint 15,065; aplite 29,939 (raw 1-bit bitmaps, fixed size).

## 0.1.2 (2026-12-06) — sky bands and fog

- Region mapping alone sent night cloudy/rain skies to flat black and the day-rain sky to one grey.
  `band_sky()` repaints the sky region (sky mask of the clear-day scene, pixel-aligned) in three
  flat bands at the 40th/80th percentile of the state's blurred brightness: night cloudy/rain/storm
  0x000055/0x0000AA/0x555555, day rain 0x555555/0x5555AA/0xAAAAAA, day storm 0x000055/0x555555/0x5555AA.
  Warm and very bright pixels (lantern, moon, stars) keep their colours; lightning is re-read from
  the generated art (bright yellow) and painted 0xFFFF55.
- The generated fog art erased the harbor. `fog_scene()` uses the clear scene of the same phase:
  day colours move 45% toward 0xAAAAAA in Lab (lightness weight 1.8), sky 0xAAAAAA; night keeps the
  night-clear colours (mixing navy with grey snapped water to purple) with sky 0x000055; one mist
  band (hills rows 30–70%) of the sky grey (day) or 0x555555 (night) over the hills only.
- Resource packs 0.1.2: emery 41,724 B; gabbro 54,099; chalk 32,803; basalt 26,904;
  diorite/flint 15,065; aplite 29,939.

## 0.1.3 (2026-12-06) — night fog, night water, lightning placement

- Night fog was indistinguishable from night-clear. `fog_scene()` at night now: restricted navy/grey
  fog palette (prevents purple water), distant rows (above the first mostly-water row) pulled 50%
  toward 0x555555, sky flat 0x000055 (no moon, stars or beam), bands: hills 0x555555, water
  0x5555AA and 0x555555. Lantern and lit windows stay lit.
- `water_mask()` must exclude the sky: the clear-day sky is cyan-blue and fell inside the teal
  hue range, which painted a slate band across the night-fog sky on the first try.
- Night cloudy/rain/storm water: large black areas in the water mask (after a 3x3 opening, so
  hull outlines survive) become 0x000055.
- Lightning: the generated bolt sat behind the time digits. Storm skies are now banded whole and a
  2 px zigzag is drawn per group (`BOLTS`): emery x 0.76 y 57–75 (right of the date line), basalt
  and B&W x 0.8 y 40–52, round screens above the time (gabbro x 0.62 y 8–30, chalk x 0.6 y 10–30).
  Colour 0xFFFF55; white on B&W.
