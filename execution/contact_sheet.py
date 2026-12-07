"""Build media/native/contact-sheet.png: the approved concept beside every Time 2 (emery) native state.

Run with /Users/danielbally/Git/.venv/bin/python3 (Pillow).
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CONCEPT = Path("/Users/danielbally/Git/.tmp/pebble-next-concepts/weather-harbor.png")
NATIVE = ROOT / "media/native"
STATES = ["day-rain", "day-clear", "night-clear", "day-snow", "day-cloudy", "day-fog", "day-storm",
          "day-rain-later", "night-cloudy", "night-fog", "night-rain", "night-snow", "night-storm",
          "offline", "weather-off", "metric-24h-date", "metric-24h-mdy", "metric-24h-dmy", "restored"]
SCALE, PAD, LABEL, COLS = 2, 24, 26, 6


def main() -> None:
    cell_w, cell_h = 200 * SCALE, 228 * SCALE
    concept = Image.open(CONCEPT).convert("RGB")
    concept = concept.resize((round(concept.width * (cell_h * 2 + LABEL) / concept.height), cell_h * 2 + LABEL))
    rows = (len(STATES) + COLS - 1) // COLS
    width = PAD * 2 + concept.width + PAD + COLS * (cell_w + PAD)
    height = PAD * 2 + rows * (cell_h + LABEL + PAD)
    sheet = Image.new("RGB", (width, height), (32, 34, 38))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    draw.text((PAD, PAD), "Approved concept (render)", fill="white", font=font)
    sheet.paste(concept, (PAD, PAD + LABEL))
    left = PAD * 2 + concept.width
    for index, name in enumerate(STATES):
        x = left + (index % COLS) * (cell_w + PAD)
        y = PAD + (index // COLS) * (cell_h + LABEL + PAD)
        frame = Image.open(NATIVE / f"emery_{name}.png").convert("RGB").resize((cell_w, cell_h), Image.NEAREST)
        draw.text((x, y), f"emery native: {name}", fill="white", font=font)
        sheet.paste(frame, (x, y + LABEL))
    sheet.save(NATIVE / "contact-sheet.png", optimize=True)
    print(NATIVE / "contact-sheet.png")
    snow_sheet(font)
    compare_sheets(font)


TARGETS = ["emery", "gabbro", "chalk", "basalt", "diorite", "flint", "aplite"]


def snow_sheet(font) -> None:
    """All seven targets in day snow, the hardest case for reading the time."""
    frames = [Image.open(NATIVE / f"{t}_day-snow.png").convert("RGBA") for t in TARGETS]
    cell = max(f.width for f in frames) * SCALE, max(f.height for f in frames) * SCALE
    sheet = Image.new("RGB", (PAD + len(frames) * (cell[0] + PAD), PAD * 2 + LABEL + cell[1]), (128, 128, 128))
    draw = ImageDraw.Draw(sheet)
    for i, (target, frame) in enumerate(zip(TARGETS, frames)):
        x = PAD + i * (cell[0] + PAD)
        backing = Image.new("RGBA", frame.size, (128, 128, 128, 255))
        backing.alpha_composite(frame)
        big = backing.convert("RGB").resize((frame.width * SCALE, frame.height * SCALE), Image.NEAREST)
        draw.text((x, PAD), f"{target} day-snow", fill="white", font=font)
        sheet.paste(big, (x, PAD + LABEL))
    sheet.save(NATIVE / "targets-snow-sheet.png", optimize=True)
    print(NATIVE / "targets-snow-sheet.png")



COMPARES = {
    "0.1.2": ("before-0.1.1", "0.1.1",
              ["night-cloudy", "night-rain", "night-storm", "day-fog", "night-fog", "day-rain", "day-storm"]),
    "0.1.3": ("before-0.1.2", "0.1.2",
              ["night-fog", "night-clear", "night-cloudy", "night-rain", "night-storm", "day-storm"]),
}


def compare_sheets(font) -> None:
    """For each revision: the earlier frames (kept under media/native/before-*) above the current ones.

    The fix-0.1.2 sheet is only rebuilt while the current frames are 0.1.2; later revisions keep it as is.
    """
    for version, (folder, old_label, names) in COMPARES.items():
        before = NATIVE / folder
        target = NATIVE / f"fix-{version}-compare.png"
        if not before.exists() or (target.exists() and version != CURRENT):
            continue
        cell_w, cell_h = 200 * SCALE, 228 * SCALE
        sheet = Image.new("RGB", (PAD + len(names) * (cell_w + PAD), PAD + 2 * (cell_h + LABEL + PAD)), (32, 34, 38))
        draw = ImageDraw.Draw(sheet)
        for i, name in enumerate(names):
            x = PAD + i * (cell_w + PAD)
            for row, (label, path) in enumerate(((old_label, before / f"emery_{name}.png"),
                                                 (version, NATIVE / f"emery_{name}.png"))):
                y = PAD + row * (cell_h + LABEL + PAD)
                draw.text((x, y), f"{label} {name}", fill="white", font=font)
                sheet.paste(Image.open(path).convert("RGB").resize((cell_w, cell_h), Image.NEAREST), (x, y + LABEL))
        sheet.save(target, optimize=True)
        print(target)


CURRENT = json.loads((ROOT / "watchface/package.json").read_text())["version"]

if __name__ == "__main__":
    main()
