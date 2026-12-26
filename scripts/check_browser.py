"""Run against a local, built app using Playwright Chromium."""

import base64
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright
from pypdf import PdfReader


def check(page, folder):
    page.goto(os.getenv("BL_URL", "http://127.0.0.1:8000"))
    page.get_by_text("Local processing").wait_for()
    page.get_by_role("button", name="Invoice").click()
    page.get_by_text("Extract document").click()
    page.locator("pre").wait_for()
    page.get_by_text("Tables", exact=True).click()
    assert page.locator("td").count() == 9
    page.get_by_text("Fields", exact=True).click()
    assert "BL-1042" in page.locator(".extract").inner_text()
    page.get_by_role("button", name="Text", exact=True).last.click()
    search = page.get_by_label("Search all pages")
    status = page.locator(".search-count")
    for width in (390, 1300):
        page.set_viewport_size({"width": width, "height": 900})
        for term, expected in [("example.org", "No matching lines."),
                               ("ধন্যবাদ", "1 matching line"), ("0", None)]:
            search.fill(term)
            count = page.locator(".hit").count()
            if expected is None:
                assert count > 1
                expected = f"{count} matching lines"
            assert status.inner_text() == expected
            assert page.evaluate("document.body.scrollWidth") <= width
        page.get_by_label("Clear search").click()
        assert status.text_content() == ""
        assert page.locator(".hit").count() == 0
    search.fill("example.org")
    page.get_by_text("No matching lines.").wait_for()
    search.fill("১০৪২")
    page.get_by_text("No matching lines.").wait_for()
    page.get_by_label("Match ০–৯ and 0–9").check()
    page.locator(".hit").filter(has_text="BL-1042").wait_for()
    page.get_by_label("Match ০–৯ and 0–9").uncheck()
    search.fill("book")
    page.locator(".hit").filter(has_text="Notebook").wait_for()
    page.get_by_label("Whole words").check()
    page.get_by_text("No matching lines.").wait_for()
    search.fill("ধন্যবাদ")
    page.locator(".hit").click()
    page.locator(".ocr-hit").first.wait_for()
    page.get_by_text("Mask area").click()
    box = page.locator(".preview").bounding_box()
    page.mouse.move(box["x"] + 6, box["y"] + 4)
    page.mouse.down()
    page.mouse.move(
        box["x"] + box["width"] * 0.55, box["y"] + box["height"] * 0.13, steps=6
    )
    page.mouse.up()
    page.get_by_text("2 masked").wait_for()
    assert "পদ্মা" not in page.locator("pre").inner_text()
    for label in ["JSON", "Searchable PDF", "Text"]:
        with page.expect_download() as event:
            page.get_by_role("button", name=label, exact=True).first.click()
        event.value.save_as(folder / event.value.suggested_filename)
    pdf = folder / "BanglaLens.pdf"
    text = PdfReader(pdf).pages[0].extract_text()
    assert "পদ্মা" not in text and "example.org" not in text and "Notebook" in text
    page.get_by_role("button", name="Undo last mask").click()
    page.get_by_text("1 masked").wait_for()
    assert "পদ্মা" in page.locator("pre").inner_text()
    page.get_by_text("New document").click()
    page.set_viewport_size({"width": 390, "height": 845})
    page.locator("input[type=file]").set_input_files(pdf)
    page.get_by_text("Extract document").click()
    page.locator("pre").wait_for()
    assert "Notebook" in page.locator("pre").inner_text()
    page.get_by_label("Search all pages").fill("noteBOOK")
    page.locator(".hit").wait_for()
    assert page.evaluate("document.body.scrollWidth") <= 390


def check_copy(page, expected):
    # Use native copy so the test also catches a stale selection or clipboard.
    page.evaluate("navigator.clipboard.writeText('before copy')")
    selected = page.locator("pre mark").evaluate("""mark => {
        const selection = window.getSelection();
        selection.selectAllChildren(mark);
        return selection.toString();
    }""")
    assert selected == expected
    page.keyboard.press("ControlOrMeta+c")
    assert page.evaluate("navigator.clipboard.readText()") == expected


def check_spans(page):
    # Replay decomposed OCR verbatim. A live engine can compose the vowel sign.
    path = Path("fixtures/search/span.json")
    case = json.loads(path.read_text(encoding="utf-8"))
    preview = base64.b64encode(path.with_suffix(".png").read_bytes()).decode()
    data = dict(case, preview=preview, masks=[], type="Document", confidence=99,
                tables=[], fields=[], summary={})
    invoice = dict(data, text="Invoice 123\nInvoice ১২৩\nInvoice 124", regions=[])
    page.route("**/api/analyze", lambda route: route.fulfill(
        json=dict(pages=[data, invoice], pdf="", automatic_redaction=True)))
    page.goto(os.getenv("BL_URL", "http://127.0.0.1:8000"))
    page.get_by_role("button", name="Invoice").click()
    page.get_by_text("Extract document").click()
    page.locator("pre").wait_for()
    page.context.grant_permissions(
        ["clipboard-read", "clipboard-write"], origin=page.evaluate("location.origin")
    )
    toggle = page.get_by_label("Match ০–৯ and 0–9")
    for enabled in (False, True, False):
        toggle.set_checked(enabled)
        for probe in case["queries"]:
            page.get_by_label("Search all pages").fill(probe["q"])
            raw = case["text"][slice(*probe["span"])]
            assert page.locator(".hit mark").text_content() == raw
            page.locator(".hit").click()
            assert page.locator("pre mark").text_content() == raw
            assert page.locator("pre").text_content() == case["text"]
            box = case["regions"][0][probe["region"]]["box"]
            x, y, right, bottom = box
            overlay = page.locator(".ocr-hit")
            for prop, pixels, size in [("left", x, 420), ("top", y, 140),
                                       ("width", right-x, 420), ("height", bottom-y, 140)]:
                percent = overlay.evaluate("(el, prop) => parseFloat(el.style[prop])", prop)
                assert abs(percent * size / 100 - pixels) < 0.01
            check_copy(page, raw)

    page.get_by_role("button", name="Copy page text").click()
    page.get_by_role("button", name="Copied", exact=True).wait_for()
    assert page.evaluate("navigator.clipboard.readText()") == case["text"]

    # Keep the same query and document so a stale result is observable.
    page.get_by_label("Whole words").check()
    page.get_by_label("Search all pages").fill("123")
    for enabled in (False, True, False):
        toggle.set_checked(enabled)
        expected = ["123", "১২৩"] if enabled else ["123"]
        assert page.locator(".hit mark").all_text_contents() == expected
        assert page.locator(".hit").count() == len(expected)
        assert page.locator(".search-count").inner_text() == (
            "2 matching lines" if enabled else "1 matching line"
        )

    # Compare actual downloads against the original, unnormalized OCR lines.
    originals = [case["text"], invoice["text"]]
    for label in ("Text", "JSON"):
        with page.expect_download() as event:
            page.locator(".exports").get_by_role("button", name=label, exact=True).click()
        exported = event.value.path().read_text(encoding="utf-8")
        if label == "Text":
            assert exported == "\n\n".join(originals)
        else:
            assert [p["text"] for p in json.loads(exported)["pages"]] == originals


if __name__ == "__main__":
    with sync_playwright() as pw, TemporaryDirectory() as tmp:
        browser = pw.chromium.launch(executable_path=os.getenv("BL_CHROMIUM"))
        check(browser.new_page(viewport={"width": 1300, "height": 940}), Path(tmp))
        check_spans(browser.new_page())
        browser.close()
        print("Browser checks passed")
