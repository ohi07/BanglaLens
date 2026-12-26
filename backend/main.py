import json
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, Form, HTTPException, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from .document import InvalidDocument, analyze
from .ocr import EngineError, configured
from .sample import example, form, receipt

app = FastAPI(title="BanglaLens", version="0.2.0", docs_url=None, redoc_url=None)
# PDFium and registered ReportLab fonts share process state.
processing = Lock()
LIMIT = 12 * 1024 * 1024


class Mask(BaseModel):
    page: int = Field(ge=0, lt=5)
    x: float = Field(ge=0, lt=1)
    y: float = Field(ge=0, lt=1)
    right: float = Field(gt=0, le=1)
    bottom: float = Field(gt=0, le=1)


@app.middleware("http")
async def headers(request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdecimal() or int(length) > LIMIT + 65536:
            return Response("A fixed-length upload up to 12 MiB is required.", 413)
        if request.headers.get("sec-fetch-site") == "cross-site":
            return Response(status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    )
    return response


@app.get("/api/status")
def status():
    return configured()


@app.get("/api/example")
def sample(kind: Literal["invoice", "receipt", "form"] = "invoice"):
    return Response(
        {"invoice": example, "receipt": receipt, "form": form}[kind](),
        media_type="image/png",
    )


@app.post("/api/analyze")
def process(
    file: UploadFile,
    language: Literal["ben", "eng", "ben+eng"] = Form("ben+eng"),
    engine: Literal["tesseract", "paddle", "handwriting"] = Form("tesseract"),
    enhance: bool = Form(False),
    redact: bool = Form(True),
    masks: str = Form("[]"),
):
    data = file.file.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise HTTPException(413, "Maximum file size is 12 MiB.")
    try:
        boxes = TypeAdapter(list[Mask]).validate_python(json.loads(masks))
        if len(boxes) > 100 or any(b.x >= b.right or b.y >= b.bottom for b in boxes):
            raise ValueError
    except (ValidationError, ValueError, RecursionError):
        raise HTTPException(
            422, "Provide up to 100 valid masking rectangles."
        ) from None
    try:
        with processing:
            return analyze(data, language, engine, enhance, redact, boxes)
    except InvalidDocument as exc:
        raise HTTPException(422, str(exc)) from None
    except EngineError as exc:
        raise HTTPException(503, str(exc)) from None


dist = Path(__file__).resolve().parents[1] / "web" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
