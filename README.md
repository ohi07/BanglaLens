# BanglaLens

Offline document OCR for Bengali and English. Read a Bangla application form, search a bilingual invoice, or turn a scanned receipt into a searchable PDF. The React workspace and FastAPI service run on the same machine.

**বাংলা ও ইংরেজি নথি থেকে লেখা, তথ্য ও সারণি বের করুন। শেয়ার করার আগে গোপন তথ্য ঢেকে দিন।**

[Contribute](CONTRIBUTING.md) · [Give feedback](https://github.com/ohi07/BanglaLens/issues/new?template=feedback.md) · [Open tasks](https://github.com/ohi07/BanglaLens/issues?q=is%3Aissue+is%3Aopen+label%3A%22help+wanted%22)

![Fictional bilingual invoice with its phone number masked and two line items extracted](docs/workspace.png)

## Run locally

With Docker Desktop running, open PowerShell or a terminal.

```sh
git clone https://github.com/ohi07/BanglaLens.git
cd BanglaLens
docker compose up --build
```

Open [localhost:8000](http://127.0.0.1:8000). Select **Invoice** under the samples, then **Extract document**. Search for `ধন্যবাদ`, check the **Fields** and **Tables** tabs and download a PDF, JSON or text file. The three samples are fictional images generated locally and run through the same OCR as uploads.

The first build downloads packages and both Tesseract language packs. After that, start the existing image offline with `docker compose up --no-build`. Stop with `docker compose down`. No API key, external OCR endpoint or database is required.

## Search Bengali text

The Text tab matches equivalent Unicode spellings while keeping the original OCR lines visible. The count includes each matching line once across all pages, even when a term repeats. Exact lines appear first. Select **Whole words** to find `কো` without `কোল`. Enable **Match ০–৯ and 0–9** to find both `৪২৫` and `425`. English search ignores case. Select a hit to highlight the original text and its OCR regions on the page.

[See four fictional sample pages, search comparisons and OCR error rates including a public screenshot check](docs/search.md).

## Try it and give feedback

Try the sample invoice. Does the extracted table match the image? For Bengali OCR errors, share a fictional line with the expected and actual text. Never attach a real ID, invoice or private scan.

[Share your experience](https://github.com/ohi07/BanglaLens/issues/new?template=feedback.md) or [report a bug](https://github.com/ohi07/BanglaLens/issues/new?template=bug.md).

### Ways to contribute

[Add a fictional Bengali search case](docs/search.md#add-a-case)

Check the issue status before starting. See the [contributor guide](CONTRIBUTING.md) for setup and checks.

## Version 0.2.0

| Feature | Scope |
| --- | --- |
| Printed OCR | Tesseract with Bengali, English or both. Best with upright scans and simple layouts. |
| Scans | JPEG, PNG, WebP and unlocked PDF. Up to 12 MiB, five PDF pages or one still image up to 32 MP. |
| Contrast | Optional OpenCV shadow correction for dark scans and local contrast enhancement for faded text. Printed scans with a small tilt may also be straightened. The preview and PDF share that rotation and retain source colors. |
| Forms | Same-line label and value pairs separated by `:`, `ঃ` or `=`. |
| Invoices and receipts | Keyword classification and rules for numbers, dates, customers, taxes and totals. The summary converts Bengali digits to ASCII. Original script stays in the text and fields. |
| Tables | Rectangular ruled grids with at least two rows and two columns. Assigns words by their center points. Merged cells, borderless tables and complex columns need review. |
| Exports | Search across pages, copy page text, or download TXT, JSON and a rebuilt searchable PDF. |
| Handwriting | Experimental PyTorch and Transformers adapter for a single cropped line. Requires a compatible Bengali checkpoint. No handwriting model is bundled or validated. |
| PaddleOCR | Optional local detector and recognizer adapter. Requires compatible model files and dependencies. |

The confidence figure is the mean engine score for visible OCR regions. It does not measure field accuracy. Results depend on typography, scan quality, layout and installed language data.

## Privacy and redaction

Keep the service on localhost. It is designed for one user and has no authentication. Requests can use temporary upload storage. Compose places temporary files in memory. The application keeps no document history. Browser downloads, clipboard content and source files remain under your control.

Automatic masking is enabled initially. It covers full lines containing detected email addresses, Bangladeshi mobile numbers, long numeric IDs, passport patterns or selected contact labels. OCR errors can leave private text visible. Names, photos, signatures and QR codes can also remain. False positives may hide legitimate numbers.

Review **every page** before sharing. Use **Mask area** and drag across the entire value to hide it. Undo removes the latest manual mask. Each change regenerates all exports. The server paints masks into the raster, removes overlapping OCR regions and builds a fresh PDF from the remaining pixels and text. Original PDF metadata, text layers, links, forms and digital signatures are discarded. A failed mask update leaves the previous result in place.

## Native setup

Tested with Python 3.12 and Node 24. On Debian or Ubuntu with these runtimes installed, run the following from the repository root.

```sh
sudo apt-get update
sudo apt-get install -y tesseract-ocr tesseract-ocr-eng fonts-noto-core fonts-dejavu-core
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python scripts/setup_ocr.py
export TESSDATA_PREFIX="$PWD/.tessdata"
npm --prefix web ci
npm --prefix web run build
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

The setup script verifies the SHA-256 digest of the Bengali `4.0.0_best_int` model from [@tesseract.js-data/ben 1.0.0](https://www.npmjs.com/package/@tesseract.js-data/ben/v/1.0.0) and copies the installed English model into the same project directory. It leaves system models untouched. Run the export command again in each new shell before starting the server or tests. Docker and GitHub Actions set this automatically.

For UI development, run `npm --prefix web run dev` in another terminal. Vite proxies API requests to port 8000. Override the font paths with `BL_BN_FONT` and `BL_EN_FONT` when needed. Use Unicode TrueType fonts with Bengali and Latin coverage respectively. Check installed languages with `tesseract --list-langs`.

## API

```sh
curl -fsS http://127.0.0.1:8000/api/status
curl -fsS http://127.0.0.1:8000/api/example -o invoice.png
curl -fsS -F file=@invoice.png -F language=ben+eng -F redact=true \
  http://127.0.0.1:8000/api/analyze -o result.json
```

`POST /api/analyze` accepts multipart form data with a content length. Send `file` and optional `language` (`ben+eng`, `ben`, `eng`), `engine` (`tesseract`, `paddle`, `handwriting`), `enhance` (default false), `redact` (default true) and `masks`. Manual masks use a zero-based page index and fractions of page width and height measured from the top left.

```json
[{"page":0,"x":0.10,"y":0.20,"right":0.70,"bottom":0.28}]
```

The response contains base64 PDF bytes in `pdf` and a `pages` array. Each page includes text, classification, fields, summary, tables, confidence, dimensions, pixel mask coordinates and a base64 PNG preview. The UI's JSON download omits the PDF and previews.

## Optional models

Use a separate Python environment for experiments. Install the base requirements first. The optional adapters have not been tested with trained weights. Model licenses and language coverage depend on the checkpoints you choose.

- **Handwriting** — Install PyTorch, torchvision, Transformers and safetensors. Set `BL_TROCR` to a local directory with a [TrOCR processor and vision encoder-decoder](https://huggingface.co/docs/transformers/model_doc/trocr), tokenizer, configuration and safetensors weights trained for Bengali. Upload one tightly cropped line. The whole line forms one OCR region.
- **PaddleOCR** — Install a compatible PaddlePaddle runtime and PaddleOCR 3.x. Set `BL_DET` and `BL_REC` to local inference directories and `BL_DET_NAME` and `BL_REC_NAME` to the matching [PaddleOCR model names](https://www.paddleocr.ai/v3.3.2/en/version3.x/pipeline_usage/OCR.html). Choose a recognizer with the script coverage you need. The adapter uses CPU inference and disables auxiliary orientation and unwarping models.

Restart the service after configuration. The engine menu checks paths and settings. Model loading happens on the first request. Test optional runtimes with networking disabled before using sensitive inputs.

## Testing and research

```sh
python -m pytest -q
python -m scripts.benchmark
```

The benchmark compares the clean bilingual invoice, a synthetic brightness gradient with seeded noise and a 29% scale copy with enhancement on and off. It reports character and word error rates, total correctness and exact table recovery. It normalizes Unicode to NFC and collapses whitespace. Character distance uses code points, so a Bengali grapheme can contribute multiple edits. Redaction is disabled for this fictional fixture.

The fixture is a regression check. For a real accuracy study, split consented documents by writer and template, keep a held-out test set and report errors separately for script mix, lighting, resolution and layout. Evaluate redaction misses independently of text accuracy.

To exercise search, masking, undo, all download formats and mobile-width PDF import, start the built service and run the browser check in another terminal.

```sh
python -m pip install playwright
python -m playwright install chromium
python -m scripts.check_browser
```

## License

[MIT](LICENSE) · Abdur Rahman Ohi
