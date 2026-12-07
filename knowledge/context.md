---
generated_by: "Claude Code CLI (claude-opus-5-5)"
timestamp: "2026-12-06"
---
# Project Context

## Identity

- Name: `harbor-watch` — Pebble watchface **Harbor** 0.1.0, UUID in `watchface/package.json`
- Profile: `workflow-python`; Deploy: `repebble`; Runtime: `pebble-native`

## Purpose

A fishing-harbor scene (red-and-white lighthouse, stone quay, cottages, red and blue boats) that
shows the real weather and time of day, plus a useful forecast: six slots (now + next five hours),
a rain line ("RAIN ENDS 11:30", "RAIN AT 12:30", "DRY 6H", "RAIN 6H+", "SNOW …") and steps.
Weather faces are the most-loved category; Daniel's scene faces are his best performers.

## Constraints

- Time 2 (`emery`) first; all seven platforms built and natively verified.
- Weather: Open-Meteo, no API key, pkjs `location` capability. Stale after 2 h -> "NO WEATHER".
- Scene art is Codex image generation (`assets/art/`), never Python-drawn; prepared by
  `execution/prepare_art.py`.
- Fixture-only code (`HB_FIXTURE`, fake steps key 20001) stays out of the production PBW.

## Out of Scope (0.1.0)

- Publishing, store upload, push.
