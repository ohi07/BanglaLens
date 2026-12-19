"""Measure Tesseract on repeatable, synthetic variants of the bilingual invoice."""

import unicodedata
from io import BytesIO

import cv2
import numpy as np
from PIL import Image

from backend.document import analyze
from backend.sample import example

REFERENCE = """পদ্মা স্টেশনারি INVOICE
Rajshahi, Bangladesh
Invoice No: BL-1042
Date: 19 Dec 2026
Customer: Sample School
Email: orders@example.org
Item Qty BDT
Notebook 2 300
Marker 5 150
Total: BDT 450
ধন্যবাদ"""


def error_rate(expected, actual):
    previous = list(range(len(actual) + 1))
    for i, left in enumerate(expected, 1):
        current = [i]
        for j, right in enumerate(actual, 1):
            current.append(
                min(previous[j] + 1, current[-1] + 1, previous[j - 1] + (left != right))
            )
        previous = current
    return previous[-1] / len(expected)


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def main():
    clean = np.array(Image.open(BytesIO(example())).convert("L"))
    rng = np.random.default_rng(42)
    shadow = np.linspace(0.10, 0.43, clean.shape[1])
    dim = np.clip(clean * shadow + rng.normal(0, 5, clean.shape), 0, 255).astype(
        "uint8"
    )
    small = cv2.resize(clean, None, fx=0.29, fy=0.29, interpolation=cv2.INTER_AREA)
    expected = normalize(REFERENCE)
    print("condition,enhance,cer,wer,correct_total,exact_table")
    for label, pixels in [("original", clean), ("dim", dim), ("small", small)]:
        for enhance in (False, True):
            data = cv2.imencode(".png", pixels)[1].tobytes()
            page = analyze(data, enhance=enhance, redact=False)["pages"][0]
            actual = normalize(page["text"])
            cer = error_rate(expected, actual)
            wer = error_rate(expected.split(), actual.split())
            total = page["summary"].get("total") == "450"
            table = page["tables"] == [
                [
                    ["Item", "Qty", "BDT"],
                    ["Notebook", "2", "300"],
                    ["Marker", "5", "150"],
                ]
            ]
            print(f"{label},{enhance},{cer:.4f},{wer:.4f},{total},{table}")


if __name__ == "__main__":
    main()
