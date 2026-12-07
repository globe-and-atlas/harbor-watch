---
generated_by: "Claude Code CLI (claude-opus-5-5)"
timestamp: "2026-12-06"
---
# Decisions

## Initial Decision

- Template profile: `workflow-python`; Deploy target: `repebble`; Runtime: `pebble-native`

## 2026-12-06 — Harbor 0.1.0 design

- **Twelve full scenes, not overlays.** Codex `--ref` edits of the master held the composition
  pixel-aligned, so every day/night × clear/cloudy/fog/rain/snow/storm state is its own image.
  Nothing folded. Only rain streaks and snowflakes are redrawn at native size (generated ones
  vanish at 200 px).
- **Slot 0 is "now".** The concept's six icons begin with the current rain, so slot 0 shows current
  conditions and slots 1–5 the next hours. pkjs sends 8 hourly slots so the row can slide forward
  for up to 2 h without a refresh.
- **Packed slots.** Each slot is one int32: tenths °C × 16 + is_day × 8 + condition. The watch
  converts units, so changing °F/°C needs no refetch.
- **Rain line from 15-minute precipitation** (Open-Meteo `minutely_15`), falling back to hourly;
  wet = ≥ 0.1 mm. Times are formatted on the watch so 12/24 h applies.
- **Defaults:** °F, 12-hour, Date Off (matches the approved concept), Steps on, Weather on.
- **Time font:** OFL Archivo Black (digits + colon only) at 60 px (emery, gabbro) and 44 px
  (chalk, basalt, diorite, flint, aplite). License in `licenses/`.
- **Colour reduction:** Lab-nearest Pebble colour or 50/50 checker of two (see
  `domain/art_pipeline.md`). **B&W:** five flat tones chosen by colour role, not luminance.

## 2026-12-06 — Harbor 0.1.1 (after Daniel's review)

- Supersedes the 0.1.0 colour-reduction and B&W bullets: flat region-mapped colours (no checkers)
  and 1-bit woodcut silhouettes; see `domain/art_pipeline.md`.
- Time and date get a solid black ring outline on every target (2 px / 1 px). Alternatives
  considered: a darker sky band (changes the concept's open sky) and an offset shadow (0.1.0,
  failed on white snow and grey cloud).
- B&W keeps a scene (option A). Option B, a weather-only layout with no scene, was not built
  because the silhouettes read as a harbor at native size; it stays the fallback if Daniel disagrees.
