"""Publish a Harbor release once (new listing, or a release on the existing one), then verify publicly.

Pattern: after-hours-watch/execution/publish_store.py. Run with the Pebble tool's Python:
  /Users/danielbally/.local/share/uv/tools/pebble-tool/bin/python execution/publish_store.py validate|publish|verify
Auth comes from the signed-in Pebble SDK account (publish_watchface_updates.account_mapping); the
token is never printed, logged or saved. A guard file is written before the POST and kept if the
outcome is ambiguous: never repeat an ambiguous POST, reconcile it against the account instead.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import zipfile
from contextlib import ExitStack
from pathlib import Path

import io

import requests
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "execution"))
from publish_watchface_updates import PublishCommand, account_mapping, fetch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".tmp/store"
API = "https://appstore-api.repebble.com"
STORE = ROOT / "media/store"
TARGETS = ["emery", "gabbro", "chalk", "basalt", "diorite", "flint", "aplite"]
STORE_TITLE = "Harbor Weather"
APP_ID = "82e6f64c75684c43b08c479a"  # created by the 0.1.3 release (release/0.1.3/store-release.json)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def save(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".new")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


def release_dir(version: str) -> Path:
    return ROOT / "release" / version


def validate():
    package = json.loads((ROOT / "watchface/package.json").read_text())
    report = json.loads((ROOT / ".tmp/production.json").read_text())
    pbw = Path(report["path"])
    assert not report["fixture"] and sha(pbw.read_bytes()) == report["sha256"], "PBW differs from build report"
    with zipfile.ZipFile(pbw) as bundle:
        app = json.loads(bundle.read("appinfo.json"))
    assert app["uuid"] == package["pebble"]["uuid"] and app["versionLabel"] == package["version"]
    assert sorted(app["targetPlatforms"]) == sorted(TARGETS)
    gate = json.loads((release_dir(package["version"]) / "live-weather-check.json").read_text())
    assert gate["all_passed"], "live weather gate has not passed"
    manifest = {item["name"]: item for item in json.loads((STORE / "manifest.json").read_text())}
    assets = []
    for target in TARGETS:
        group = sorted(STORE.glob(target + "_*"))
        assert len(group) == 5 and group[0].name == target + "_01_weather.gif", target
        for index, path in enumerate(group):
            assert sha(path.read_bytes()) == manifest[path.name]["sha256"], path.name
            with Image.open(path) as image:
                assert path.suffix == ".gif", "stills must be GIFs: the store re-encodes PNGs"
                if index == 0:
                    assert image.n_frames >= 5 and image.info["loop"] == 0
                else:
                    assert getattr(image, "n_frames", 1) == 1
        assets.extend(group)
    for icon in ("icon-small.png", "icon-large.png"):
        assert sha((STORE / icon).read_bytes()) == manifest[icon]["sha256"]
    description = (ROOT / "media/description.txt").read_text()
    notes = (ROOT / "media/release-notes.txt").read_text()
    report.update(uuid=app["uuid"], version=app["versionLabel"])
    return pbw, report, assets, description, notes


def publish() -> None:
    pbw, report, assets, description, notes = validate()
    folder = release_dir(report["version"])
    receipt = folder / "store-release.json"
    guard = folder / "inflight.json"
    if receipt.exists():
        print("Existing receipt for this version. Skipping POST.", flush=True)
        return
    if guard.exists():
        raise RuntimeError("Ambiguous previous write. Reconcile before another upload.")
    token, mapping = account_mapping()
    existing = PublishCommand._lookup_app_id_case_insensitive(mapping, report["uuid"])
    if existing and existing != APP_ID:
        raise RuntimeError("UUID maps to an unexpected listing; reconcile before uploading")
    if existing:
        # Update path: a new release on the existing listing, replacing every gallery.
        endpoint = f"{API}/api/dashboard/apps/{existing}/releases"
        data = {"version": report["version"], "isPublished": "true", "releaseNotes": notes,
                "replaceScreenshots": "true"}
        paths = [("pbwFile", pbw)]
    else:
        endpoint = API + "/api/dashboard/apps"
        data = {"name": STORE_TITLE, "type": "watchface", "version": report["version"],
                "expectedUuid": report["uuid"], "description": description, "source": "",
                "releaseNotes": notes, "visible": "true", "isPublished": "true"}
        paths = [("pbwFile", pbw), ("iconSmall", STORE / "icon-small.png"), ("iconLarge", STORE / "icon-large.png")]
    paths.extend(("screenshots_" + path.name.split("_")[0], path) for path in assets)
    save(guard, {"uuid": report["uuid"], "sha256": report["sha256"], "endpoint": endpoint, "started_at": time.time()})
    with ExitStack() as stack:
        mime = {".gif": "image/gif", ".png": "image/png"}
        files = [(key, (path.name, stack.enter_context(path.open("rb")), mime.get(path.suffix, "application/octet-stream")))
                 for key, path in paths]
        try:
            response = requests.post(endpoint, headers={"Authorization": "Bearer " + token},
                                     data=data, files=files, timeout=(15, 300))
        except requests.RequestException:
            raise RuntimeError("Upload outcome ambiguous. Guard retained. Do not repeat POST.") from None
    if not response.ok:
        save(STATE / "error.json", {"status": response.status_code, "body": response.text[:1000]})
        raise RuntimeError(f"Upload failed (HTTP {response.status_code}). Inspect .tmp/store/error.json before retrying.")
    payload = response.json()
    save(STATE / f"response-{report['version']}.json", payload)
    app_id = existing or PublishCommand._extract_app_id(payload)
    if not app_id:
        raise RuntimeError("Successful response has no app ID. Reconcile the guard.")
    result = {"app_id": app_id, "store_title": STORE_TITLE, "watch_name": "Harbor", "version": report["version"],
              "uuid": report["uuid"], "url": f"https://apps.repebble.com/{app_id}", "sha256": report["sha256"],
              "path": "release update, replaceScreenshots" if existing else "new listing",
              "platforms": TARGETS, "uploaded_assets": [p.name for p in assets],
              "screenshot_results": payload.get("screenshotResults", {}), "public_verified": False,
              "published_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    save(receipt, result)
    guard.unlink()
    print(result["url"], flush=True)


def verify() -> None:
    pbw, report, assets, description, _ = validate()
    receipt_path = release_dir(report["version"]) / "store-release.json"
    receipt = json.loads(receipt_path.read_text())
    app_id = receipt["app_id"]
    proof = {"url": receipt["url"], "version": report["version"], "checks": {}, "galleries": {}}
    html = fetch(f"https://apps.repebble.com/{app_id}?release_check={time.time_ns()}").decode()
    proof["checks"]["listing_visible"] = STORE_TITLE in html
    matched, pending = [], []
    for target in TARGETS:
        api = json.loads(fetch(f"{API}/api/v1/apps/id/{app_id}?hardware={target}&t={time.time_ns()}"))
        app = api["data"][0]
        release = app["latest_release"]
        if target == TARGETS[0]:
            proof["checks"]["version"] = release["version"] == report["version"]
            proof["checks"]["title"] = app["title"] == STORE_TITLE
            proof["checks"]["description_saved"] = app["description"].strip() == description.strip()
            proof["checks"]["visible"] = bool(app.get("visible", True))
            proof["pbw_url"] = release["pbw_file"]
            proof["checks"]["pbw_bytes_equal"] = sha(fetch(release["pbw_file"])) == report["sha256"]
        urls = [next(iter(item.values())) for item in app["screenshot_images"]]
        group = [p for p in assets if p.name.startswith(target + "_")]
        proof["galleries"][target] = urls
        ok = len(urls) == len(group)
        for path, url in zip(group, urls):
            data = fetch(url)
            same = sha(data) == sha(path.read_bytes())
            record = {"file": path.name, "url": url, "bytes_equal": same}
            if not same:
                # The store re-encodes PNG uploads to palette PNGs (GIFs pass through untouched).
                # Count visible pixels whose colour changed; alpha-0 corners are ignored.
                with Image.open(io.BytesIO(data)) as public, Image.open(path) as local:
                    a, b = public.convert("RGBA"), local.convert("RGBA")
                    changed = sum(1 for x, y in zip(a.getdata(), b.getdata())
                                  if (x[3] or y[3]) and x != y)
                    record.update(public_size=list(a.size), size_equal=a.size == b.size,
                                  visible_pixels_changed=changed, pixels=a.size[0] * a.size[1])
            ok = ok and same
            matched.append(record)
        if not ok:
            pending.append(target)
        proof["checks"][f"gallery_{target}_leads_with_gif"] = len(urls) == len(group) and urls[0].endswith(".gif") \
            and matched[-len(group)]["bytes_equal"]
        proof["checks"][f"gallery_{target}_all_bytes_equal"] = ok
    proof["matched_assets"] = matched
    proof["public_verified"] = all(proof["checks"].values())
    proof["checked_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    save(release_dir(report["version"]) / "public-proof.json", proof)
    if proof["public_verified"]:
        receipt["public_verified"] = True
        save(receipt_path, receipt)
        print("PUBLIC VERIFIED " + receipt["url"], flush=True)
    else:
        print("NOT YET VERIFIED: " + ", ".join(k for k, v in proof["checks"].items() if not v), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["validate", "publish", "verify"])
    action = parser.parse_args().action
    if action == "validate":
        validate()
        print("VALID")
    elif action == "publish":
        publish()
    else:
        verify()
