import base64
import json
from io import BytesIO

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from backend import ocr
from backend.extract import lines_of, mask_rows, parse, sensitive
from backend.main import app
from backend.sample import example, form, receipt

client = TestClient(app)


def submit(data, **params):
    return client.post("/api/analyze", files={"file": ("scan", data)}, data=params)


@pytest.mark.parametrize(
    "text",
    [
        "০১৭১২-৩৪৫৬৭৮",
        "NID: ১২৩৪ ৫৬৭৮ ৯০",
        "+880 1712 345678",
        "AB1234567",
        "user@example.org",
        "ফোনঃ ০১৭",
    ],
)
def test_sensitive(text):
    assert sensitive(text)
    assert not sensitive("Total: 1,230.00")


def test_fields_and_numbers():
    result = parse(["রসিদ নংঃ ১২৭", "নামঃ মিতা", "ভ্যাটঃ ৪৫", "সর্বমোটঃ ৳১,২৫০.৫০"])
    assert result["type"] == "Receipt"
    assert result["summary"] == {
        "number": "127",
        "customer": "মিতা",
        "tax": "45",
        "total": "1250.50",
    }
    assert result["fields"][-1]["value"] == "৳১,২৫০.৫০"


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("VAT (15%): 45.00", "45.00"),
        ("ভ্যাট (১৫%): ৳৪৫.৫০", "45.50"),
        ("Tax (7.5%): 30.00", "30.00"),
        ("VAT: 15%", None),
    ],
)
def test_tax_with_percentage_rate(line, expected):
    summary = parse([line])["summary"]
    assert summary.get("tax") == expected


def test_parse_nfd_bengali():
    original = "সর্বম\u09c7\u09beটঃ ৪৫০"
    assert parse([original])["text"] == original
    result = parse(["রসিদ নংঃ ১২৭", "সর্বম\u09c7\u09beটঃ ৪৫০"])
    assert result["type"] == "Receipt"
    assert result["summary"] == {"number": "127", "total": "450"}


def test_invoice():
    response = submit(example())
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    output = response.json()
    page = output["pages"][0]
    assert page["type"] == "Invoice"
    assert page["summary"]["total"] == "450"
    assert page["tables"][0][1] == ["Notebook", "2", "300"]
    assert "example.org" not in json.dumps(output)
    assert len(page["masks"]) == 1
    preview = np.asarray(Image.open(BytesIO(base64.b64decode(page["preview"]))))
    x, y, r, b = page["masks"][0]
    assert not preview[y:b, x:r].any()
    pdf = PdfReader(BytesIO(base64.b64decode(output["pdf"])))
    text = pdf.pages[0].extract_text()
    assert "ধন্যবাদ" in text and "Notebook" in text
    assert "example.org" not in text
    assert not np.asarray(pdf.pages[0].images[0].image)[y:b, x:r].any()


def test_manual_mask():
    masks = [{"page": 0, "x": 0, "y": 0.58, "right": 0.46, "bottom": 0.65}]
    response = submit(example(), masks=json.dumps(masks), redact="false").json()
    page = response["pages"][0]
    assert "example.org" in page["text"]
    assert "Notebook" not in page["text"]
    assert not page["tables"][0][1][0]
    pdf = PdfReader(BytesIO(base64.b64decode(response["pdf"])))
    assert "Notebook" not in pdf.pages[0].extract_text()


def test_form():
    # Compare only the generated form so failures distinguish OCR from over-masking.
    image = form()
    raw = submit(image, language="ben", redact="false").json()["pages"][0]
    page = submit(image, language="ben").json()["pages"][0]
    assert "রাজশাহী" in raw["text"]
    assert "রাজশাহী" in page["text"]
    assert page["masks"] and "০১৭" not in page["text"]
    assert len(page["masks"]) == 1


def test_missed_line_coordinates(monkeypatch):
    gray = np.full((280, 360), 255, dtype=np.uint8)
    for y in (35, 145):
        gray[y : y + 28, 30:150:3] = 0
    gray[215:217, :] = 0  # A horizontal rule is not a third line.
    first = ocr.Word("নাম", (30, 35, 148, 63), 96)
    calls = []

    def recognize(image, language, psm):
        calls.append(psm)
        if psm == 6:
            return [first]
        h, w = image.shape
        return [ocr.Word("০১৭০০০০০০০০", (14, 14, w - 14, h - 14), 90)]

    monkeypatch.setattr(ocr, "_tesseract", recognize)
    monkeypatch.setattr(ocr, "languages", lambda: ["ben"])
    words = ocr.printed(gray, "ben")
    assert calls == [6, 7]
    assert words[1].box == (30, 145, 148, 173)
    masks = mask_rows(gray, lines_of(words))
    assert len(masks) == 1
    assert not gray[145:173].any()
    assert gray[35:63].any()


def test_receipt():
    page = submit(receipt(), language="eng", enhance="true").json()["pages"][0]
    assert page["type"] == "Receipt"
    assert page["summary"]["total"] == "100"


def document(count):
    data = BytesIO()
    pdf = Canvas(data, pagesize=(280, 190))
    pdf.setTitle("Private source title")
    for _ in range(count):
        pdf.setFont("Helvetica", 18)
        pdf.drawString(25, 110, "Receipt")
        pdf.drawString(25, 65, "Total: 350")
        pdf.showPage()
    pdf.save()
    return data.getvalue()


def test_pdf_rebuilt():
    result = submit(document(2), language="eng").json()
    assert len(result["pages"]) == 2
    pdf = PdfReader(BytesIO(base64.b64decode(result["pdf"])))
    assert len(pdf.pages) == 2
    assert "Private source title" not in str(pdf.metadata)
    assert "350" in pdf.pages[1].extract_text()


def test_limits():
    assert submit(document(6)).status_code == 422
    assert submit(b"bad image").status_code == 422
    assert submit(b"%PDF-broken").status_code == 422
    assert submit(b"0" * (12 * 1024 * 1024 + 1)).status_code == 413
    assert submit(receipt(), language="fra").status_code == 422
    assert submit(receipt(), masks='[{"page":0,"x":1}]').status_code == 422


def test_no_model(monkeypatch):
    monkeypatch.delenv("BL_TROCR", raising=False)
    assert submit(receipt(), engine="handwriting").status_code == 503


def test_shadow_correction():
    original = np.asarray(Image.open(BytesIO(example())).convert("L"))
    light = np.linspace(0.1, 0.43, original.shape[1])
    noise = np.random.default_rng(42).normal(0, 5, original.shape)
    shadow = np.clip(original * light + noise, 0, 255).astype("uint8")
    buffer = BytesIO()
    Image.fromarray(shadow).save(buffer, "PNG")
    page = submit(buffer.getvalue(), enhance="true").json()["pages"][0]
    assert page["summary"]["total"] == "450"
    assert page["tables"][0][2][-1] == "150"


def test_uneven_lighting_keeps_noisy_page_readable():
    from pathlib import Path

    from scripts.benchmark import error_rate, normalize
    from scripts.ocr_fixtures import render

    path = Path(__file__).resolve().parents[1] / "fixtures/search/pages.json"
    pages = json.loads(path.read_text(encoding="utf-8"))
    sample = next(p for p in pages if p["id"] == "noisy")
    page = submit(render(sample), language="ben", enhance="true").json()["pages"][0]
    expected = normalize(" ".join(sample["lines"]))
    assert error_rate(expected, normalize(page["text"])) < 0.25


def test_regions_follow_visible_text():
    words = [ocr.Word("🙂", (1, 1, 5, 10), 90),
             ocr.Word("কে\u09be!", (7, 1, 19, 10), 95),
             ocr.Word("next", (21, 1, 35, 10), 97)]
    from backend.document import visible_regions

    regions = visible_regions([words])[0]
    assert [(r["start"], r["end"]) for r in regions] == [(0, 2), (3, 7), (8, 12)]
    page = submit(example(), masks=json.dumps([
        {"page": 0, "x": 0, "y": 0, "right": 1, "bottom": 0.15}
    ])).json()["pages"][0]
    assert "পদ্মা" not in page["text"]
    assert len(page["regions"]) == len(page["text"].splitlines())
    assert all(r["box"][1] >= page["height"] * 0.15 for row in page["regions"] for r in row)


def test_skewed_table():
    rotated = Image.open(BytesIO(example())).rotate(4, expand=True, fillcolor="white")
    data = BytesIO()
    rotated.save(data, "PNG")
    page = submit(data.getvalue(), enhance="true").json()["pages"][0]
    assert abs(page["rotation"] + 4) <= 0.5
    assert page["tables"][0][1][0] == "Notebook"
