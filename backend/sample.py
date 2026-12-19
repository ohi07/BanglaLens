"""Fictional bilingual example, rendered and recognized through the normal pipeline."""

from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

from .document import BN, EN


def example():
    image = Image.new("RGB", (1340, 1580), "white")
    pen = ImageDraw.Draw(image)
    navy = "#172f42"
    teal = "#006955"

    def write(x, y, s, size=44, font=EN, color=navy):
        pen.text((x, y), s, font=ImageFont.truetype(font, size), fill=color)

    write(100, 78, "পদ্মা স্টেশনারি", 72, BN, teal)
    write(100, 202, "Rajshahi, Bangladesh", 40)
    write(930, 112, "INVOICE", 65)
    pen.line((100, 310, 1240, 310), fill=teal, width=5)
    write(100, 372, "Invoice No: BL-1042")
    write(100, 464, "Date: 19 Dec 2026")
    write(100, 556, "Customer: Sample School")
    write(100, 648, "Email: orders@example.org")
    for x in (100, 650, 890, 1240):
        pen.line((x, 800, x, 1160), fill=navy, width=3)
    for i, row in enumerate(
        [("Item", "Qty", "BDT"), ("Notebook", "2", "300"), ("Marker", "5", "150")]
    ):
        y = 800 + 120 * i
        pen.line((100, y, 1240, y), fill=navy, width=3)
        for x, s in zip([135, 700, 960], row):
            write(x, y + 29, s)
    pen.line((100, 1160, 1240, 1160), fill=navy, width=3)
    write(745, 1230, "Total: BDT 450", 54)
    write(100, 1394, "ধন্যবাদ", 55, BN, teal)
    out = BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def receipt():
    return simple(
        [
            "PADMA BOOKS",
            "CASH RECEIPT",
            "Receipt No: R-820",
            "Date: 19 Dec 2026",
            "Paper   BDT 80",
            "Pen   BDT 20",
            "Total: BDT 100",
            "Thank you",
        ],
        EN,
    )


def form():
    return simple(
        [
            "আবেদন ফরম",
            "নামঃ সুমন",
            "জেলাঃ রাজশাহী",
            "বিভাগঃ বিজ্ঞান",
            "তারিখঃ ১৯ ডিসেম্বর",
            "মোবাইলঃ ০১৭০০০০০০০০",
        ],
        BN,
    )


def simple(lines, font):
    image = Image.new("RGB", (1030, 160 + 110 * len(lines)), "white")
    pen = ImageDraw.Draw(image)
    for row, line in enumerate(lines):
        pen.text(
            (75, 64 + 110 * row),
            line,
            fill="#1a3040",
            font=ImageFont.truetype(font, 62 if not row else 50),
        )
    out = BytesIO()
    image.save(out, "PNG")
    return out.getvalue()
