"""Geometry, form parsing and conservative line-level masking."""

import re
import unicodedata

import cv2
import numpy as np

DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
PII = re.compile(
    r"@|\b(?:nid|passport|mobile|phone|email|e-mail|telephone|account|address)\b|"
    r"জাতীয় পরিচ|জাতীয় পরিচ|মোবাইল|ফোন|ঠিকানা|ইমেইল|পাসপোর্ট|হিসাব নম্বর|"
    r"(?<!\d)(?:\+?88)?01[3-9]\d{8}(?!\d)|(?<!\d)\d{10,}(?!\d)|"
    r"\b[A-Z]{1,2}\d{7,8}\b",
    re.IGNORECASE,
)
FIELD = re.compile(r"^([^:=ঃ]{1,55}?)\s*[:=ঃ]\s*(.+)$")
TAGS = {
    "number": r"(?:invoice|receipt|চালান|রসিদ)\s*(?:number|no\.?|নং|নম্বর|#)?",
    "date": r"(?:date|তারিখ)",
    "total": r"(?:grand total|total(?: due)?|amount due|সর্বমোট|মোট(?: টাকা)?)",
    "tax": r"(?:tax|vat|ভ্যাট|কর)",
    "customer": r"(?:customer|name|নাম|ক্রেতা)",
}


def sensitive(text):
    normalized = unicodedata.normalize("NFC", text).translate(DIGITS)
    return bool(
        PII.search(normalized) or PII.search(re.sub(r"[\s.()\-]+", "", normalized))
    )


def parse(lines):
    # Preserve the OCR code points for display, copying and text/JSON exports.
    original = "\n".join(lines)
    lines = unicodedata.normalize("NFC", original).split("\n")
    fields, summary = [], {}
    for line in lines:
        match = FIELD.match(line)
        if match:
            fields.append({"label": match[1].strip(), "value": match[2].strip()})
        for key, pattern in TAGS.items():
            m = re.fullmatch(
                pattern + r"(?:\s*[:ঃ=#-]\s*|\s+)(.+)", line, re.IGNORECASE
            )
            if not m:
                continue
            value = m[1].strip().translate(DIGITS)
            if key in {"tax", "total"}:
                amount = re.search(
                    r"\d[\d,]*(?:\.\d+)?",
                    re.sub(r"\d[\d,]*(?:\.\d+)?\s*%", "", value),
                )
                if not amount:
                    continue
                value = amount[0].replace(",", "")
            summary[key] = value
            break
    text = "\n".join(lines)
    if re.search(r"invoice|চালান", text, re.IGNORECASE):
        kind = "Invoice"
    elif re.search(r"receipt|রসিদ|cash memo|ক্যাশ মেমো", text, re.IGNORECASE):
        kind = "Receipt"
    else:
        kind = "Form" if fields else "Document"
    return {"type": kind, "fields": fields, "summary": summary, "text": original}


def lines_of(words):
    rows = []
    for word in sorted(words, key=lambda w: (w.box[1] + w.box[3], w.box[0])):
        _, top, _, bottom = word.box
        if rows:
            a, b = rows[-1][0].box[1::2]
            if min(bottom, b) - max(top, a) >= 0.4 * min(bottom - top, b - a):
                rows[-1].append(word)
                continue
        rows.append([word])
    return [sorted(row, key=lambda w: w.box[0]) for row in rows]


def mask_rows(image, rows):
    height, width = image.shape[:2]
    masks = []
    for row in rows:
        if sensitive(" ".join(w.text for w in row)):
            y0 = min(w.box[1] for w in row)
            y1 = max(w.box[3] for w in row)
            pad = max(5, (y1 - y0) // 4)
            top, bottom = max(0, y0 - pad), min(height, y1 + pad)
            image[top:bottom, :] = 0
            masks.append([0, top, width, bottom])
    return masks


def visible(word, masks):
    x, y, r, b = word.box
    return all(
        r <= left or x >= right or b <= top or y >= bottom
        for left, top, right, bottom in masks
    )


def locate_grids(gray):
    """Find connected ruling lines, then project each axis to get cell borders."""
    height, width = gray.shape
    ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    horizontal = cv2.morphologyEx(
        ink, cv2.MORPH_OPEN, np.ones((1, max(45, width // 8)), np.uint8)
    )
    vertical = cv2.morphologyEx(
        ink, cv2.MORPH_OPEN, np.ones((max(40, height // 16), 1), np.uint8)
    )
    contours = cv2.findContours(
        horizontal | vertical, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )[0]

    def centers(profile, offset):
        positions = np.flatnonzero(profile > 0.60 * 255)
        return [
            int(group.mean()) + offset
            for group in np.split(positions, np.where(np.diff(positions) > 3)[0] + 1)
            if len(group)
        ]

    grids = []
    clean = gray.copy()
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if w < width // 5 or h < 40:
            continue
        xs = centers(vertical[y : y + h, x : x + w].mean(axis=0), x)
        ys = centers(horizontal[y : y + h, x : x + w].mean(axis=1), y)
        if 3 <= len(xs) <= 41 and 3 <= len(ys) <= 201:
            grids.append((xs, ys))
            for xx in xs:
                cv2.line(clean, (xx, y), (xx, y + h), 255, 8)
            for yy in ys:
                cv2.line(clean, (x, yy), (x + w, yy), 255, 8)
    return clean, sorted(grids, key=lambda grid: grid[1][0])


def extract_tables(grids, words):
    tables = []
    for xs, ys in grids:
        cells = [[""] * (len(xs) - 1) for _ in range(len(ys) - 1)]
        for word in words:
            x, y, r, b = word.box
            i, j = (
                np.searchsorted(ys, (y + b) / 2) - 1,
                np.searchsorted(xs, (x + r) / 2) - 1,
            )
            if 0 <= i < len(cells) and 0 <= j < len(cells[0]):
                cells[i][j] = (cells[i][j] + " " + word.text).strip()
        tables.append(cells)
    return tables
