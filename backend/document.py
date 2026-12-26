"""Rasterize, recognize and rebuild exports from the approved pixels and words."""

import base64
import io
import math
import os
import re
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageOps
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from .extract import extract_tables, lines_of, locate_grids, mask_rows, parse, visible
from .ocr import EngineError, recognize

MAX_PAGES = 5
MAX_PIXELS = 6_000_000
MAX_TOTAL = 20_000_000
FONT_DIR = Path("/usr/share/fonts/truetype")
BN = os.getenv("BL_BN_FONT", str(FONT_DIR / "noto/NotoSansBengali-Regular.ttf"))
EN = os.getenv("BL_EN_FONT", str(FONT_DIR / "dejavu/DejaVuSans.ttf"))


class InvalidDocument(Exception):
    pass


def rasterize(data):
    if data.startswith(b"%PDF-"):
        with pdfium.PdfDocument(data) as pdf:
            if not 1 <= len(pdf) <= MAX_PAGES:
                raise InvalidDocument("Use a PDF of 1–5 pages.")
            for page in pdf:
                w, h = page.get_size()
                if not (1 <= w <= 15000 and 1 <= h <= 15000):
                    raise InvalidDocument("Unsupported PDF dimensions.")
                scale = min(
                    3,
                    math.sqrt(
                        (min(MAX_PIXELS, MAX_TOTAL // len(pdf)) - 20000) / (w * h)
                    ),
                    5000 / max(w, h),
                )
                bitmap = page.render(scale=scale, draw_annots=True)
                yield np.array(bitmap.to_pil().convert("RGB"))
                bitmap.close()
                page.close()
    else:
        with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as source:
            if (
                source.width * source.height > 32_000_000
                or max(source.size) > 12000
                or getattr(source, "n_frames", 1) != 1
            ):
                raise InvalidDocument(
                    "Use a still image up to 32 megapixels and 12,000 pixels per side."
                )
            photo = ImageOps.exif_transpose(source)
            factor = min(
                1,
                math.sqrt(MAX_PIXELS / (photo.width * photo.height)),
                5000 / max(photo.size),
            )
            photo.thumbnail(
                (max(1, int(photo.width * factor)), max(1, int(photo.height * factor)))
            )
            rgba = photo.convert("RGBA")
            white = Image.new("RGB", photo.size, "white")
            white.paste(rgba, mask=rgba.getchannel("A"))
            yield np.array(white)


@lru_cache
def register_fonts():
    for name, path in (("Latin", EN), ("Bengali", BN)):
        if not Path(path).is_file():
            raise EngineError("PDF fonts missing. Configure BL_BN_FONT and BL_EN_FONT.")
        pdfmetrics.registerFont(TTFont(name, path))


def add_pdf_page(pdf, image, rows):
    register_fonts()
    h, w = image.shape[:2]
    ratio = 1 / 3
    pdf.setPageSize((w * ratio, h * ratio))
    pdf.drawImage(ImageReader(Image.fromarray(image)), 0, 0, w * ratio, h * ratio)
    for row in rows:
        for word in row:
            x, y, r, b = word.box
            size = max(1, (b - y) * 0.88 * ratio)
            spans = re.findall(
                r"[\u0980-\u09ff\u200c\u200d]+|[^\u0980-\u09ff\u200c\u200d]+", word.text
            )
            runs = [
                ("Bengali" if "\u0980" <= s[0] <= "\u09ff" else "Latin", s)
                for s in spans
            ]
            natural = sum(pdfmetrics.stringWidth(s, font, size) for font, s in runs)
            line = pdf.beginText(x * ratio, (h - b) * ratio + size * 0.13)
            line.setTextRenderMode(3)
            line.setHorizScale(100 * (r - x) * ratio / max(0.1, natural))
            for font, s in runs:
                line.setFont(font, size)
                line.textOut(s)
            pdf.drawText(line)
    pdf.showPage()


def encode(data):
    return base64.b64encode(data).decode("ascii")


def deskew(image):
    """Find small, consistent text-line tilts by horizontal ink projection."""
    h, w = image.shape[:2]
    scale = min(1, 900 / max(h, w))
    if min(h, w) * scale < 80:
        return image, 0.0
    thumb = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(thumb, cv2.COLOR_RGB2GRAY)
    ink = cv2.threshold(gray, 0, 1, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
    if not 0.003 < ink.mean() < 0.35:
        return image, 0.0
    y, x = ink.shape

    def score(degrees):
        matrix = cv2.getRotationMatrix2D((x / 2, y / 2), degrees, 1)
        rows = cv2.warpAffine(ink, matrix, (x, y), flags=cv2.INTER_NEAREST)
        return np.var(rows.sum(axis=1))

    baseline = score(0)
    angle = max(range(-7, 8), key=score)
    if angle == 0 or abs(angle) == 7 or score(angle) < 1.25 * baseline:
        return image, 0.0
    angle = float(max(np.arange(angle - 0.5, angle + 0.6, 0.25), key=score))
    # Scale to fit the original canvas. Preview, masks and PDF share this geometry.
    sine = abs(math.sin(math.radians(angle)))
    zoom = 1 / (1 + max(w / h, h / w) * sine)
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, zoom)
    return cv2.warpAffine(image, matrix, (w, h), borderValue=(255, 255, 255)), angle


def enhance_scan(gray):
    # Divide by a smooth estimate of the paper brightness before amplifying contrast.
    # Direct histogram equalization can turn sensor noise in shadows into false text.
    low, high = np.percentile(gray, [20, 80])
    # Uneven illumination can leave the bright side above the dark-page cutoff.
    shadow = high < 220 and high - low > 50
    if high < 165 or low < 100 or shadow:
        smooth = cv2.GaussianBlur(gray, (5, 5), 1.05)
        background = cv2.morphologyEx(
            smooth, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8)
        )
        flat = cv2.divide(smooth, np.maximum(background, 1), scale=255)
        return np.clip((flat.astype(np.float32) - 70) * 1.9, 0, 255).astype(np.uint8)
    contrast = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(gray)
    return cv2.normalize(contrast, None, 0, 255, cv2.NORM_MINMAX)


def visible_regions(rows):
    """Map only surviving OCR regions to offsets in each displayed line."""
    result = []
    for row in rows:
        line = []
        cursor = 0
        for word in row:
            end = cursor + len(word.text.encode("utf-16-le")) // 2
            line.append({"start": cursor, "end": end, "box": word.box})
            cursor = end + 1  # One space between OCR words
        result.append(line)
    return result


def analyze(
    data, language="ben+eng", engine="tesseract", enhance=False, redact=True, masks=()
):
    try:
        images = list(rasterize(data))
    except InvalidDocument:
        raise
    except Exception as exc:
        raise InvalidDocument(
            "Cannot read file. Use a valid PNG, JPEG, WebP or unlocked PDF."
        ) from exc
    if any(m.page >= len(images) for m in masks):
        raise InvalidDocument("Mask refers to a missing page.")
    stream = io.BytesIO()
    pdf = Canvas(stream, pageCompression=1)
    results = []
    for index, image in enumerate(images):
        h, w = image.shape[:2]
        if min(h, w) < 16:
            raise InvalidDocument("Document dimensions are too small.")
        angle = 0.0
        if enhance and engine != "handwriting":
            image, angle = deskew(image)
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        if enhance:
            gray = enhance_scan(gray)
        clean, grids = locate_grids(gray)
        rows = lines_of(recognize(clean, engine, language))
        hidden = mask_rows(image, rows) if redact else []
        for m in masks:
            if m.page == index:
                left, top, right, bottom = (
                    int(m.x * w),
                    int(m.y * h),
                    math.ceil(m.right * w),
                    math.ceil(m.bottom * h),
                )
                image[top:bottom, left:right] = 0
                hidden.append([left, top, right, bottom])
        safe = [[word for word in row if visible(word, hidden)] for row in rows]
        safe = [row for row in safe if row]
        words = [word for row in safe for word in row]
        scores = [word.confidence for word in words if word.confidence is not None]
        add_pdf_page(pdf, image, safe)
        preview = Image.fromarray(image)
        preview.thumbnail((1600, 2000))
        png = io.BytesIO()
        preview.save(png, format="PNG")
        results.append(
            {
                **parse([" ".join(word.text for word in row) for row in safe]),
                "tables": extract_tables(grids, words),
                "confidence": round(sum(scores) / len(scores), 1) if scores else None,
                "words": len(words),
                "regions": visible_regions(safe),
                "rotation": angle,
                "masks": hidden,
                "width": w,
                "height": h,
                "preview": encode(png.getvalue()),
            }
        )
    pdf.save()
    return {
        "engine": engine,
        "language": language if engine == "tesseract" else "model",
        "automatic_redaction": redact,
        "pages": results,
        "pdf": encode(stream.getvalue()),
    }
