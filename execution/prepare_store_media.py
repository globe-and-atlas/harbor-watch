"""Prepare Harbor store media from native captures: per target one looping weather GIF and four stills.

Inputs: media/native/<target>_<state>.png from `capture_native.py --all-scenes` (native resolution;
round targets carry transparent corners). Outputs in media/store/: <target>_01_weather.gif,
<target>_02_day-rain.gif, _03_night-clear.gif, _04_day-snow.gif, _05_celsius-24h-date.gif,
icon-small.png (80x80), icon-large.png (144x144) and manifest.json.
Stills are single-frame GIFs on the fixed Pebble palette: the store re-encoded 0.1.3's PNG stills
(recolouring up to 586 pixels) but passes GIFs through byte-exact.
Run with /Users/danielbally/Git/.venv/bin/python3.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "media/native"
OUT = ROOT / "media/store"
TARGETS = {"emery": (200, 228), "gabbro": (260, 260), "chalk": (180, 180), "basalt": (144, 168),
           "diorite": (144, 168), "flint": (144, 168), "aplite": (144, 168)}
GIF_SCENES = ["day-clear", "day-cloudy", "day-rain", "day-storm", "day-fog", "day-snow",
              "night-clear", "night-cloudy", "night-rain", "night-storm", "night-fog", "night-snow"]
STILLS = [("day-rain", "day-rain"), ("night-clear", "night-clear"), ("day-snow", "day-snow"),
          ("metric-24h-date", "celsius-24h-date")]
LEVELS = (0, 85, 170, 255)
TRANSPARENT = 64  # palette slot after the 64 Pebble colours
TABLE = [v for r in LEVELS for g in LEVELS for b in LEVELS for v in (r, g, b)] + [0] * (768 - 192)
PALETTE = Image.new("P", (1, 1))
PALETTE.putpalette(TABLE)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def gif_frame(path: Path) -> Image.Image:
    """Exact Pebble colours on a fixed palette; transparent pixels (round corners) -> slot 64."""
    with Image.open(path) as source:
        rgba = source.convert("RGBA")
    frame = rgba.convert("RGB").quantize(palette=PALETTE, dither=Image.Dither.NONE)
    alpha = rgba.getchannel("A").load()
    pixels = frame.load()
    for y in range(frame.height):
        for x in range(frame.width):
            if alpha[x, y] == 0:
                pixels[x, y] = TRANSPARENT
    return frame


def visible(path_or_image) -> list:
    """RGBA pixels with every fully transparent pixel normalised, for exact comparison."""
    image = path_or_image if isinstance(path_or_image, Image.Image) else Image.open(path_or_image)
    return [px if px[3] else (0, 0, 0, 0) for px in image.convert("RGBA").getdata()]


def icons() -> None:
    """Square crop of the master art around the lighthouse and boats, reduced to Pebble colours."""
    with Image.open(ROOT / "assets/art/master-day-clear.png") as art:
        crop = art.convert("RGB").crop((560, 250, 1350, 1040))
    for size, label in ((80, "small"), (144, "large")):
        icon = crop.resize((size, size), Image.Resampling.LANCZOS)
        icon = icon.quantize(palette=PALETTE, dither=Image.Dither.NONE).convert("RGB")
        icon.save(OUT / f"icon-{label}.png")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    records = []
    for target, size in TARGETS.items():
        frames = [gif_frame(NATIVE / f"{target}_{scene}.png") for scene in GIF_SCENES]
        lead = OUT / f"{target}_01_weather.gif"
        frames[0].save(lead, save_all=True, append_images=frames[1:], duration=1100, loop=0, disposal=2,
                       transparency=TRANSPARENT, optimize=False)
        with Image.open(lead) as result:
            assert result.size == size and result.n_frames == len(frames) and result.info["loop"] == 0
        assert lead.stat().st_size < 4_400_000
        with Image.open(lead) as result:
            for index, scene in enumerate(GIF_SCENES):
                result.seek(index)
                assert visible(result.convert("RGBA")) == visible(NATIVE / f"{target}_{scene}.png"), (target, scene)
        for old in OUT.glob(f"{target}_0[2-5]_*.png"):
            old.unlink()  # 0.1.3 PNG stills
        for index, (state, label) in enumerate(STILLS, 2):
            source = NATIVE / f"{target}_{state}.png"
            still = OUT / f"{target}_{index:02d}_{label}.gif"
            with Image.open(source) as image:
                assert image.size == size, (source, image.size)
            gif_frame(source).save(still, transparency=TRANSPARENT, optimize=False)
            with Image.open(still) as encoded:
                assert getattr(encoded, "n_frames", 1) == 1
                assert visible(encoded) == visible(source), still.name  # exact native pixels
        for path in sorted(OUT.glob(target + "_*")):
            with Image.open(path) as image:
                records.append({"name": path.name, "size": list(image.size),
                                "frames": getattr(image, "n_frames", 1), "sha256": sha(path)})
    icons()
    for label in ("small", "large"):
        path = OUT / f"icon-{label}.png"
        records.append({"name": path.name, "size": list(Image.open(path).size), "frames": 1, "sha256": sha(path)})
    (OUT / "manifest.json").write_text(json.dumps(records, indent=2) + "\n")
    print(f"prepared {len(records)} store assets in {OUT}")


if __name__ == "__main__":
    main()
