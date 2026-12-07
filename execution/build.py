"""Test Harbor and build it, keeping fixture builds out of dist/.

python3 execution/build.py            # tests + production PBW -> dist/Harbor-<version>.pbw
python3 execution/build.py --fixture  # tests + fixture PBW -> .tmp/native/fixture.pbw
python3 execution/build.py --host-only
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WATCHFACE = ROOT / "watchface"
SDK = Path.home() / "Library/Application Support/Pebble SDK/SDKs/4.33.1"
VENV_PY = Path("/Users/danielbally/Git/.venv/bin/python3")
FIXTURE_SYMBOLS = ("fixture_steps",)


def run(command, **kwargs):
    print("+", " ".join(str(c) for c in command), flush=True)
    subprocess.run(command, check=True, **kwargs)


def host_tests(work: Path) -> None:
    code = WATCHFACE / "src/c"
    binary = work / "test_model"
    run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(code),
         str(ROOT / "tests/host/test_model.c"), str(code / "model.c"), "-o", str(binary)])
    run([str(binary)])
    run(["node", str(ROOT / "tests/host/test_weather.js")])
    run(["node", "--check", str(WATCHFACE / "src/pkjs/index.js")])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", action="store_true")
    parser.add_argument("--host-only", action="store_true")
    parser.add_argument("--skip-art", action="store_true", help="reuse existing resources")
    args = parser.parse_args()
    work = ROOT / ".tmp"
    work.mkdir(exist_ok=True)
    host_tests(work)
    if not args.skip_art:
        run([str(VENV_PY), str(ROOT / "execution/prepare_art.py")])
    if args.host_only:
        return
    env = {k: v for k, v in os.environ.items() if k != "HB_FIXTURE"}
    if args.fixture:
        env["HB_FIXTURE"] = "1"
    for command in ("clean", "build"):
        run(["pebble", command], cwd=WATCHFACE, env=env)
    for lock in WATCHFACE.glob(".lock-waf*"):
        lock.unlink()  # holds the whole shell environment; never keep it
    package = json.loads((WATCHFACE / "package.json").read_text())
    version = package["version"]
    output = work / "native" if args.fixture else ROOT / "dist"
    output.mkdir(parents=True, exist_ok=True)
    artifact = output / ("fixture.pbw" if args.fixture else f"Harbor-{version}.pbw")
    shutil.copy2(WATCHFACE / "build/watchface.pbw", artifact)
    shutil.copy2(WATCHFACE / "build/js/message_keys.json", work / "message_keys.json")
    report = {"version": version, "fixture": args.fixture, "path": str(artifact),
              "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(), "resource_bytes": {}}
    with zipfile.ZipFile(artifact) as archive:
        info = json.loads(archive.read("appinfo.json"))
        assert info["uuid"] == package["pebble"]["uuid"]
        assert info["targetPlatforms"] == package["pebble"]["targetPlatforms"]
    nm = SDK / "toolchain/arm-none-eabi/bin/arm-none-eabi-nm"
    for target in package["pebble"]["targetPlatforms"]:
        size = (WATCHFACE / f"build/{target}/app_resources.pbpack").stat().st_size
        report["resource_bytes"][target] = size
        if not args.fixture and nm.exists():
            symbols = subprocess.run([str(nm), str(WATCHFACE / f"build/{target}/pebble-app.elf")],
                                     check=True, capture_output=True, text=True).stdout
            assert not any(line.split()[-1] in FIXTURE_SYMBOLS for line in symbols.splitlines() if line.split()), \
                f"fixture symbol in production {target}"
    (work / ("fixture.json" if args.fixture else "production.json")).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
