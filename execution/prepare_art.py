"""Prepare Harbor's native scene resources from the generated harbor art.

Inputs: assets/art/<phase>-<condition>.png (day-clear comes from master-day-clear.png).
Outputs: watchface/resources/images/<group>/<phase>-<condition>.png and the media list in
watchface/package.json. Deterministic: the same art always gives the same bytes.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "assets/art"
RESOURCES = ROOT / "watchface/resources"
PACKAGE = ROOT / "watchface/package.json"

# Order matches the C Condition enum: CLEAR, CLOUD, FOG, RAIN, SNOW, STORM.
CONDITIONS = ("clear", "cloudy", "fog", "rain", "snow", "storm")
PHASES = ("day", "night")
LEVELS = (0, 85, 170, 255)

# group -> (scene width, scene height, platforms, one-bit)
GROUPS = {
    "emery": (200, 158, ["emery"], False),
    "gabbro": (260, 178, ["gabbro"], False),
    "chalk": (180, 116, ["chalk"], False),
    "basalt": (144, 108, ["basalt"], False),
    "bw": (144, 108, ["aplite", "diorite", "flint"], True),
}
# Source crop: bottom edge and horizontal centre in source pixels (1448 x 1086 art).
CROP_BOTTOM = 1040
CROP_CENTRE = 724
FONTS = [
    {"type": "font", "name": "FONT_TIME_60", "file": "fonts/ArchivoBlack-Regular.ttf",
     "characterRegex": "[0-9:]", "targetPlatforms": ["emery", "gabbro"]},
    {"type": "font", "name": "FONT_TIME_44", "file": "fonts/ArchivoBlack-Regular.ttf",
     "characterRegex": "[0-9:]", "targetPlatforms": ["chalk", "basalt", "aplite", "diorite", "flint"]},
]


def palette_image() -> Image.Image:
    image = Image.new("P", (1, 1))
    rgb = [c for r in LEVELS for g in LEVELS for b in LEVELS for c in (r, g, b)]
    image.putpalette(rgb + [0] * (768 - len(rgb)))
    return image


_PAL = np.array([(r, g, b) for r in LEVELS for g in LEVELS for b in LEVELS], float)


def _lab(rgb: np.ndarray) -> np.ndarray:
    c = rgb / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


_PAL_LAB = _lab(_PAL)


def source(phase: str, condition: str) -> Image.Image:
    name = "master-day-clear" if (phase, condition) == ("day", "clear") else f"{phase}-{condition}"
    return Image.open(ART / f"{name}.png").convert("RGB")


def crop(image: Image.Image, width: int, height: int) -> Image.Image:
    aspect = width / height
    crop_h = min(CROP_BOTTOM, round(image.width / aspect))
    crop_w = round(crop_h * aspect)
    left = max(0, min(image.width - crop_w, CROP_CENTRE - crop_w // 2))
    top = CROP_BOTTOM - crop_h
    return image.crop((left, top, left + crop_w, CROP_BOTTOM)).resize((width, height), Image.Resampling.LANCZOS)


def _edges(image: Image.Image, threshold: float) -> np.ndarray:
    rgb = np.asarray(image, float)
    fine = np.asarray(image.filter(ImageFilter.GaussianBlur(1.2)), float)
    edge = (np.abs(rgb - fine).sum(-1) > threshold).astype(np.uint8) * 255
    return np.asarray(Image.fromarray(edge).filter(ImageFilter.MaxFilter(3))) > 0


def flatten(image: Image.Image, threshold: float, radius: float = 4) -> tuple[Image.Image, np.ndarray]:
    """Smooth flat areas (sky, water, fog) while keeping outlines, masts and ropes.

    A normalized blur over non-edge pixels only, so edge colours never bleed into skies.
    Returns the flattened image and the edge mask.
    """
    rgb = np.asarray(image, float)
    edge = _edges(image, threshold)
    flat = (~edge).astype(float)

    def blur(channel: np.ndarray) -> np.ndarray:
        return np.asarray(Image.fromarray(np.clip(channel, 0, 255).astype(np.uint8))
                          .filter(ImageFilter.GaussianBlur(radius)), float)

    weight = blur(flat * 255) / 255
    smooth = np.stack([blur(rgb[..., c] * flat) for c in range(3)], -1) / np.maximum(weight, 1e-3)[..., None]
    smooth = np.where(weight[..., None] > 0.05, smooth, rgb)
    return Image.fromarray(np.where(edge[..., None], rgb, smooth).clip(0, 255).astype(np.uint8)), edge


def region_map(image: Image.Image, threshold: float, colours: int = 24) -> Image.Image:
    """Flat Pebble colours by region: cluster the scene, then give each cluster one palette colour.

    0.1.0 used Lab-nearest colours plus 50/50 checkers; on the watch the checkers read as grain.
    Here every pixel gets a solid colour. Each cluster centre gets a saturation lift (the palette
    has few muted tones) and is snapped to the Lab-nearest Pebble colour (lightness weighted 1.8, chroma 1.3; with equal weights night navy flipped to bright cobalt).
    Small islands inside flat areas are merged into their surroundings.
    """
    flat, edge = flatten(image, threshold)
    clustered = flat.quantize(colors=colours, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE)
    centres = np.array(clustered.getpalette()[:colours * 3], float).reshape(-1, 3)
    hsv = np.asarray(Image.fromarray(centres.reshape(1, -1, 3).astype(np.uint8)).convert("HSV"), float)[0]
    hsv[:, 1] = np.minimum(255, hsv[:, 1] * 1.35)
    lifted = np.asarray(Image.fromarray(hsv.reshape(1, -1, 3).astype(np.uint8), "HSV").convert("RGB"), float)[0]
    weights = np.array([1.8, 1.3, 1.3])
    choice = (((_lab(lifted)[:, None] - _PAL_LAB[None]) * weights) ** 2).sum(-1).argmin(1)
    index = choice[np.asarray(clustered)]
    return Image.fromarray(_PAL[merge_islands(index, edge)].astype(np.uint8))


def merge_islands(index: np.ndarray, edge: np.ndarray) -> np.ndarray:
    """Merge flat-area colour islands under 1% of the frame into the colour around them."""
    limit = index.size // 100
    out = index.copy()
    for colour in np.unique(index):
        labels, count = ndimage.label(out == colour, structure=np.ones((3, 3)))
        sizes = ndimage.sum(np.ones_like(labels), labels, range(1, count + 1))
        for label, size in enumerate(sizes, start=1):
            if size >= limit:
                continue
            region = labels == label
            if edge[region].any():
                continue  # detail such as a mast, window or rope
            ring = ndimage.binary_dilation(region, structure=np.ones((3, 3))) & ~region
            if ring.any():
                values, counts = np.unique(out[ring], return_counts=True)
                out[region] = values[counts.argmax()]
    return out


def add_weather(image: Image.Image, condition: str, phase: str, seed: str, one_bit: bool) -> Image.Image:
    """Sparse, crisp precipitation drawn at native size (the generated streaks are smoothed away)."""
    width, height = image.size
    rng = random.Random(seed)
    draw = ImageDraw.Draw(image)
    if condition in ("rain", "storm"):
        count = width * height // (280 if condition == "storm" else 380)
        colour = (255, 255, 255) if one_bit else ((170, 170, 170) if phase == "day" else (85, 170, 255))
        for _ in range(count):
            x, y = rng.randrange(-6, width), rng.randrange(-6, height)
            length = rng.choice((5, 6))
            draw.line((x, y, x + length // 2, y + length), fill=colour)
    elif condition == "snow" and (phase == "night" or one_bit):
        for _ in range(width * height // 420):
            x, y = rng.randrange(0, width - 1), rng.randrange(0, height - 1)
            draw.rectangle((x, y, x + 1, y + 1), fill=(255, 255, 255))
    return image


# Edge threshold per state: higher smooths away the generated streaks and flakes (night snow,
# rain, storm) so only the sparse overlay remains; day snow keeps its illustrated flakes.
def edge_threshold(phase: str, condition: str) -> float:
    if condition in ("rain", "storm") or (phase, condition) == ("night", "snow"):
        return 90
    return 18


def colour_scene(scene: Image.Image, phase: str, condition: str) -> Image.Image:
    return region_map(scene, edge_threshold(phase, condition))


def sky_mask(colour: np.ndarray) -> np.ndarray:
    """Pixels reached from the top edge through colours that occur in the top three rows."""
    keys = colour[..., 0] * 65536 + colour[..., 1] * 256 + colour[..., 2]
    allowed = np.isin(keys, np.unique(keys[:3]))
    return np.cumprod(allowed, axis=0) > 0


def _hex(value: int) -> np.ndarray:
    return np.array([(value >> 16) & 255, (value >> 8) & 255, value & 255], float)


# Sky palettes for the states whose skies collapsed to flat black or grey in 0.1.1, darkest band
# first. Night skies stay in the dark blues of night-clear; day rain follows the concept's slate.
SKY_BANDS = {
    ("night", "cloudy"): (0x000055, 0x0000AA, 0x555555),
    ("night", "rain"): (0x000055, 0x0000AA, 0x555555),
    ("night", "storm"): (0x000055, 0x0000AA, 0x555555),
    ("day", "rain"): (0x555555, 0x5555AA, 0xAAAAAA),
    ("day", "storm"): (0x000055, 0x555555, 0x5555AA),
}


def band_sky(colour: Image.Image, state: Image.Image, sky: np.ndarray, bands: tuple[int, int, int],
             storm: bool = False) -> Image.Image:
    """Repaint the sky in three flat bands chosen by the state's own cloud brightness.

    The sky region comes from the clear-day composition (pixel-aligned with every variant).
    Lightning, moon, stars and lantern glow (warm or very bright pixels) keep their region colours.
    """
    rgb = np.asarray(colour, float).copy()
    grey = np.asarray(state.convert("L").filter(ImageFilter.GaussianBlur(2.5)), float)
    hsv = np.asarray(colour.convert("HSV"), float)
    warm = (hsv[..., 0] * 360 / 255 > 20) & (hsv[..., 0] * 360 / 255 < 75) & (hsv[..., 1] > 110) & (hsv[..., 2] > 150)
    bright = np.asarray(colour.convert("L"), float) > 200  # lightning, moon, stars
    # Storm skies are repainted whole: the generated bolt sits behind the time digits, so a
    # bolt is drawn in clear sky afterwards (draw_bolt).
    target = sky if storm else sky & ~warm & ~bright
    values = grey[target]
    if values.size == 0:
        return colour
    low, high = np.quantile(values, (0.4, 0.8))
    index = np.where(grey < low, 0, np.where(grey < high, 1, 2))
    index = ndimage.median_filter(index, size=5)
    painted = np.stack([_hex(b) for b in bands])[index]
    rgb[target] = painted[target]
    return Image.fromarray(rgb.astype(np.uint8))


# Lightning placement per group, clear of the time digits, the date line and the lighthouse
# (x as a fraction of width, top row, height). Emery/basalt: below the time, right of the date;
# round screens: above the time, inside the circle.
BOLTS = {"emery": (0.76, 57, 18), "gabbro": (0.62, 8, 22), "chalk": (0.6, 10, 20),
         "basalt": (0.8, 40, 12), "bw": (0.8, 40, 12)}


def draw_bolt(image: Image.Image, group: str, colour) -> Image.Image:
    """A zigzag lightning bolt, 2 px wide, at the group's clear-sky position."""
    fx, top, height = BOLTS[group]
    x = round(image.width * fx)
    points = [(x + height * 0.25, top), (x - height * 0.1, top + height * 0.5),
              (x + height * 0.15, top + height * 0.5), (x - height * 0.2, top + height)]
    ImageDraw.Draw(image).line([(round(a), round(b)) for a, b in points], fill=colour, width=2)
    return image


def night_water(colour: Image.Image, base: Image.Image) -> Image.Image:
    """Give night harbors navy water: large black areas in the water become 0x000055.

    Region mapping sent night-cloudy/rain water to flat black. Thin black outlines (hulls,
    ropes) are kept by an opening of the black mask; ripples and waves keep their colours.
    """
    rgb = np.asarray(colour, float).copy()
    water = water_mask(base)
    black = (rgb.sum(-1) == 0) & water
    open_black = ndimage.binary_opening(black, structure=np.ones((3, 3)))
    rgb[open_black] = _hex(0x000055)
    return Image.fromarray(rgb.astype(np.uint8))


def water_mask(base: Image.Image) -> np.ndarray:
    """Harbor water in the clear-day colours: teal hues below the sky (the clear-day sky is
    also cyan-blue; the blue hull is excluded by hue)."""
    hsv = np.asarray(base.convert("HSV"), float)
    hue, sat = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255
    water = (hue >= 150) & (hue < 200) & (sat > 0.4) & ~sky_mask(np.asarray(base).astype(int))
    labels, count = ndimage.label(water)
    if count == 0:
        return water
    sizes = ndimage.sum(water, labels, range(1, count + 1))
    keep = [i + 1 for i, size in enumerate(sizes) if size >= water.size // 50]
    return np.isin(labels, keep)


def fog_scene(clear: Image.Image, base: Image.Image, sky: np.ndarray, phase: str) -> Image.Image:
    """Fog over a visible harbor, built from the clear scene of the same phase.

    The generated fog variants washed the lighthouse, cottages and boats out entirely.
    Day: every colour moves 45% toward 0xAAAAAA in Lab; sky 0xAAAAAA; a mist band over the hills.
    Night: colours are restricted to a navy/grey fog palette (free mixing snapped navy water to
    purple); the distant row (cottages, far quay, lighthouse body) moves 50% toward grey; the
    sky loses moon, stars and beam; and grey/slate bands lie across the hills and the water.
    The lantern and lit windows stay lit.
    """
    rgb = np.asarray(clear, float)
    hsv = np.asarray(base.convert("HSV"), float)  # regions found in the clear-day colours
    hue, sat = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255
    hills = (hue >= 75) & (hue < 165) & (sat > 0.35) & ~sky
    water = water_mask(base)
    height, width = rgb.shape[:2]
    yy = np.mgrid[0:height, 0:width][0]
    if phase == "day":
        mixed = _lab(rgb) * 0.55 + _lab(_hex(0xAAAAAA)[None])[0] * 0.45
        out = _PAL[(((mixed[..., None, :] - _PAL_LAB) * np.array([1.8, 1.0, 1.0])) ** 2).sum(-1).argmin(-1)]
        out[sky] = _hex(0xAAAAAA)
        bands = [(hills, 0.3, 0.7, 0xAAAAAA)]
    else:
        fog_palette = np.stack([_hex(v) for v in (0x000000, 0x000055, 0x005555, 0x0055AA, 0x555555,
                                                  0x5555AA, 0xAAAAAA, 0xAAAAFF, 0xFFFFFF, 0xFFFF55,
                                                  0xFFAA00, 0xAA0000, 0xFF5555)])
        hsv_c = np.asarray(clear.convert("HSV"), float)
        lit = (hsv_c[..., 0] * 360 / 255 > 20) & (hsv_c[..., 0] * 360 / 255 < 75) & (hsv_c[..., 1] > 110)
        water_rows = np.where(water.mean(1) > 0.3)[0]
        near = water_rows.min() if water_rows.size else height
        distant = ~sky & (yy < near) & ~lit
        lab = _lab(rgb)
        lab = np.where(distant[..., None], lab * 0.5 + _lab(_hex(0x555555)[None])[0] * 0.5, lab)
        fog_lab = _lab(fog_palette)
        out = fog_palette[(((lab[..., None, :] - fog_lab) * np.array([1.8, 1.0, 1.0])) ** 2).sum(-1).argmin(-1)]
        out[lit & ~water] = rgb[lit & ~water]               # lantern, lit windows
        out[sky] = _hex(0x000055)                           # no moon, stars or beam
        out[water & lit] = _hex(0x0055AA)                   # softened reflections
        bands = [(hills, 0.25, 0.65, 0x555555), (water, 0.12, 0.3, 0x5555AA), (water, 0.55, 0.68, 0x555555)]
    for region, start, end, colour in bands:
        rows = np.where(region.any(1))[0]
        if rows.size:
            top, bottom = rows.min(), rows.max()
            band = (yy >= top + (bottom - top) * start) & (yy <= top + (bottom - top) * end) & region
            out[band] = _hex(colour)
    return Image.fromarray(out.astype(np.uint8))


def one_bit(base: Image.Image, state: Image.Image, phase: str, condition: str) -> Image.Image:
    """Deliberate 1-bit woodcut: bold silhouettes from the clear-day scene, weather from the state.

    The ground (lighthouse, quay, cottages, boats, hills, water) always comes from the flat
    clear-day colour scene, which is pixel-aligned with every variant, so the silhouettes stay
    identical and clean. Only the sky (and snow cover, fog lines) changes with the weather.
    Day: white water and walls, black hills and red hulls, 50% checker only for stone and slate.
    Night: black water, hills and sky; walls, cabins, hulls and lighthouse white.
    0.1.0 dithered each variant by luminance and the harbor turned into grey mud.
    """
    rgb = np.asarray(base, float)
    hsv = np.asarray(base.convert("HSV"), float)
    hue, sat = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255
    light = np.asarray(base.convert("L"), float) / 255
    sky = sky_mask(rgb.astype(int))
    red = ((hue < 25) | (hue > 330)) & (sat > 0.5)
    warm = (hue >= 25) & (hue < 75) & (sat > 0.5)
    green = (hue >= 75) & (hue < 150) & (sat > 0.4)
    water = (hue >= 150) & (hue < 260) & (sat > 0.4)
    grey = sat <= 0.4
    WHITE, HALF, BLACK = 2, 1, 0
    tone = np.full(light.shape, BLACK)
    if phase == "day":
        tone[grey & (light > 0.72)] = WHITE
        tone[grey & (light > 0.25) & (light <= 0.72)] = HALF
        tone[warm | water] = WHITE
    else:
        tone[grey & (light > 0.72)] = WHITE
        tone[grey & (light > 0.25) & (light <= 0.72)] = HALF
        tone[warm | red] = WHITE
    if condition == "snow":
        tone[green] = WHITE  # snow on the hills; the outlines keep them apart
        snow_light = np.asarray(state.convert("L"), float) / 255
        tone[~sky & (snow_light > 0.8)] = WHITE
    # Sky by condition. The state image supplies clouds, moon, stars and lightning.
    state_light = np.asarray(state.convert("L"), float) / 255
    bright = state_light > (0.72 if phase == "day" else 0.5)
    if phase == "day" and condition in ("clear", "fog"):
        tone[sky] = WHITE
    else:
        tone[sky] = BLACK
        if condition == "cloudy" or (phase == "night" and condition != "storm"):
            tone[sky & bright] = WHITE  # storm bolts are drawn separately, clear of the time
        if phase == "night" and condition == "cloudy":
            tone[sky & (state_light > 0.25) & ~bright] = HALF
    yy, xx = np.mgrid[0:light.shape[0], 0:light.shape[1]]
    white = np.where(tone == HALF, (xx + yy) % 2 == 0, tone == WHITE)
    if phase == "night" or condition not in ("clear", "fog"):
        # Black sky: a white ridge line where the ground meets it keeps hills and tower in view.
        ridge = ~sky & np.vstack([np.zeros((1, sky.shape[1]), bool), sky[:-1]])
        white = white | ridge
    if condition == "fog":
        # Mist as sparse horizontal lines across the hills and harbor mouth.
        height = light.shape[0]
        lines = (yy > height * 0.35) & (yy < height * 0.68) & (yy % 4 == 0)
        white = np.where(lines, phase == "night", white)
    return Image.fromarray((white * 255).astype(np.uint8)).convert("1", dither=Image.Dither.NONE)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="report sizes without writing")
    args = parser.parse_args()
    palette = palette_image()
    media = []
    totals = {}
    for group, (width, height, platforms, mono) in GROUPS.items():
        folder = RESOURCES / "images" / group
        folder.mkdir(parents=True, exist_ok=True)
        totals[group] = 0
        base = colour_scene(crop(source("day", "clear"), width, height), "day", "clear")
        night_clear = colour_scene(crop(source("night", "clear"), width, height), "night", "clear")
        base_sky = sky_mask(np.asarray(base).astype(int))
        for phase in PHASES:
            for condition in CONDITIONS:
                state_source = crop(source(phase, condition), width, height)
                scene = colour_scene(state_source, phase, condition)
                seed = f"{group}-{phase}-{condition}"
                if mono:
                    mono_scene = add_weather(one_bit(base, scene, phase, condition).convert("RGB"), condition,
                                             phase, seed, True)
                    if condition == "storm":
                        mono_scene = draw_bolt(mono_scene, group, (255, 255, 255))
                    final = mono_scene.convert("1", dither=Image.Dither.NONE)
                else:
                    if condition == "fog":
                        scene = fog_scene(base if phase == "day" else night_clear, base, base_sky, phase)
                    elif (phase, condition) in SKY_BANDS:
                        scene = band_sky(scene, state_source, base_sky, SKY_BANDS[(phase, condition)],
                                         storm=condition == "storm")
                    if phase == "night" and condition in ("cloudy", "rain", "storm"):
                        scene = night_water(scene, base)
                    final = add_weather(scene, condition, phase, seed, False)
                    if condition == "storm":
                        final = draw_bolt(final, group, (255, 255, 85))
                    final = final.quantize(palette=palette, dither=Image.Dither.NONE)
                path = folder / f"{phase}-{condition}.png"
                if not args.dry_run:
                    final.save(path, optimize=True)
                totals[group] += path.stat().st_size if path.exists() else 0
                media.append({
                    "type": "bitmap" if mono else "png",
                    "name": f"SCENE_{phase.upper()}_{condition.upper()}",
                    "file": f"images/{group}/{phase}-{condition}.png",
                    "targetPlatforms": platforms,
                })
    if not args.dry_run:
        package = json.loads(PACKAGE.read_text())
        package["pebble"]["resources"]["media"] = FONTS + media
        PACKAGE.write_text(json.dumps(package, indent=2) + "\n")
    print(json.dumps({"source_png_bytes": totals}))


if __name__ == "__main__":
    main()
