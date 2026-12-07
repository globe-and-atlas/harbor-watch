---
generated_by: "Claude Code CLI (claude-opus-5-5)"
timestamp: "2026-12-06"
---
# Build and native capture

```bash
python3 execution/build.py                      # tests + art + production -> dist/Harbor-0.1.0.pbw
python3 execution/build.py --fixture --skip-art # fixture PBW -> .tmp/native/fixture.pbw
/Users/danielbally/.local/share/uv/tools/pebble-tool/bin/python execution/capture_native.py [targets]
/Users/danielbally/.local/share/uv/tools/pebble-tool/bin/python execution/capture_native.py --production emery aplite
/Users/danielbally/Git/.venv/bin/python3 execution/contact_sheet.py
```

- `pebble build` worked directly here (Pebble Tool 5.0.40, SDK 4.33.1); `build.py` deletes
  `.lock-waf*` after every build.
- Capture boots one isolated QEMU per target on a private flash copy (deleted afterwards), injects
  weather with the production message keys, and asserts: all states distinct; the reinstall frame
  equals the °C/24 h/date frame. Offline is produced by moving the watch clock 3 h past the data.
- Sleep ~1.2 s after `_set_time` before AppMessages (see ERRORS).
- Fixture build only adds key 20001 = fake step count, guarded by `PBL_HEALTH` so aplite stays
  step-less. `build.py` asserts no `fixture_steps` symbol in production ELFs.

## Store release (0.1.3)

```bash
/Users/danielbally/Git/.venv/bin/python3 execution/prepare_store_media.py
/Users/danielbally/.local/share/uv/tools/pebble-tool/bin/python execution/publish_store.py validate|publish|verify
```

- Store media needs `capture_native.py --all-scenes <targets>` so every target has all 12 scenes for its GIF.
- `publish` writes `.tmp/store/inflight.json` before the POST and `release/<v>/store-release.json` after; never
  repeat an ambiguous POST.
- `verify` reads the public API `GET /api/v1/apps/id/<id>?hardware=<platform>`, which returns that
  platform's ordered gallery (the listing HTML only shows emery in full and one cover per other platform).
- Upload stills as GIFs: PNG stills are re-encoded by the store (see ERRORS).
