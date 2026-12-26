"""Compare OCR on tilted, faded and split-line pages and an optional public crop."""
import argparse
import hashlib
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

from backend.document import analyze
from backend.sample import example, simple
from backend.document import BN
from scripts.benchmark import REFERENCE, error_rate, normalize


def measure(name, image, reference, language):
    data = BytesIO()
    image.save(data, "PNG")
    for enhance in (False, True):
        page = analyze(data.getvalue(), language=language, enhance=enhance, redact=False)["pages"][0]
        expected, actual = normalize(reference), normalize(page["text"])
        print(name, enhance, page["rotation"], f"CER {error_rate(expected, actual):.2%}",
              f"WER {error_rate(expected.split(), actual.split()):.2%}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-page", type=Path)
    args = parser.parse_args()
    image = Image.open(BytesIO(example())).convert("L")
    measure("skew", image.rotate(4, expand=True, fillcolor=255), REFERENCE, "ben+eng")
    faded = Image.fromarray((211 + np.asarray(image) * 0.16).astype("uint8"))
    measure("faded", faded, REFERENCE, "ben+eng")
    lines = ["বাংলা শব্দ", "বিশ্ববি-", "দ্যালয়", "বাংলাদেশ"]
    measure("split", Image.open(BytesIO(simple(lines, BN))), "\n".join(lines), "ben")
    if args.public_page:
        raw = args.public_page.read_bytes()
        if hashlib.sha256(raw).hexdigest() != "92162b0c43e3ab78b4d8456d6acd85015089b03a7e4ea3c3475dd582ed64deb7":
            parser.error("Use the documented public sample only.")
        crop = Image.open(BytesIO(raw)).convert("L").crop((0, 143, 675, 258))
        data = BytesIO()
        crop.save(data, "PNG")
        for enhance in (False, True):
            page = analyze(data.getvalue(), language="ben+eng", enhance=enhance)["pages"][0]
            output = Path("exports") / "search"
            output.mkdir(parents=True, exist_ok=True)
            (output / f"public-{int(enhance)}.txt").write_text(page["text"], encoding="utf-8")


if __name__ == "__main__":
    main()
