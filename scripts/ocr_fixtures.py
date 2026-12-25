"""Render fictional pages and score OCR independently of search."""
import json
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from backend.document import BN, EN, analyze
from backend.sample import example
from scripts.benchmark import error_rate, normalize

ROOT = Path(__file__).resolve().parents[1]


def render(page):
    if page["id"] == "table":
        return example()
    lines = page["lines"]
    image = Image.new("L", (1100, 100 + 90 * len(lines)), 255)
    draw = ImageDraw.Draw(image)
    fonts = {font: ImageFont.truetype(font, 48) for font in (BN, EN)}
    for row, line in enumerate(lines):
        x = 75
        for word in line.split():
            font = fonts[EN if word.isascii() else BN]
            draw.text((x, 85 + 90 * row), word, font=font, fill=17, anchor="ls")
            x += round(font.getlength(word)) + 16
    if page["id"] == "noisy":
        rng = np.random.default_rng(42)
        shadow = np.linspace(0.32, 0.8, image.width)
        scan = np.asarray(image) * shadow + rng.normal(0, 10, image.size[::-1])
        image = Image.fromarray(np.clip(scan, 0, 255).astype("uint8"))
    output = BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


def main():
    out = ROOT / "exports" / "search"
    out.mkdir(parents=True, exist_ok=True)
    fixtures = ROOT / "fixtures" / "search" / "pages.json"
    for page in json.loads(fixtures.read_text(encoding="utf-8")):
        data = render(page)
        name = page["id"]
        (out / f"{name}.png").write_bytes(data)
        expected = "\n".join(page["lines"])
        (out / f"{name}.txt").write_text(expected, encoding="utf-8")
        for enhance in (False, True):
            result = analyze(data, language=page["language"], redact=False, enhance=enhance)
            actual = result["pages"][0]["text"]
            mode = "enhanced" if enhance else "ocr"
            (out / f"{name}.{mode}.txt").write_text(actual, encoding="utf-8")
            ref, hyp = normalize(expected), normalize(actual)
            print(name, mode, f"CER {error_rate(ref, hyp):.2%}",
                  f"WER {error_rate(ref.split(), hyp.split()):.2%}")


if __name__ == "__main__":
    main()
