"""Run against a local, built app using Playwright Chromium."""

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


if __name__ == "__main__":
    with sync_playwright() as pw, TemporaryDirectory() as tmp:
        browser = pw.chromium.launch(executable_path=os.getenv("BL_CHROMIUM"))
        check(browser.new_page(viewport={"width": 1300, "height": 940}), Path(tmp))
        browser.close()
        print("Browser checks passed")
