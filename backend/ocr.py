"""OCR engines produce words or regions in image coordinates (left, top, right, bottom)."""

import os
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


class EngineError(Exception):
    pass


@dataclass
class Word:
    text: str
    box: tuple[int, int, int, int]
    confidence: float | None


def languages():
    try:
        result = subprocess.run(
            ["tesseract", "--list-langs"],
            capture_output=True,
            text=True,
            timeout=6,
            check=True,
        )
        return sorted({"ben", "eng"}.intersection(result.stdout.splitlines()))
    except (OSError, subprocess.SubprocessError):
        return []


def configured():
    def ready(*keys):
        return all(os.getenv(k) and Path(os.environ[k]).is_dir() for k in keys)

    return {
        "languages": languages(),
        "paddle": bool(
            ready("BL_DET", "BL_REC")
            and os.getenv("BL_DET_NAME")
            and os.getenv("BL_REC_NAME")
        ),
        "handwriting": ready("BL_TROCR"),
    }


def printed(gray, language):
    if not set(language.split("+")) <= set(languages()):
        raise EngineError(
            "Missing Tesseract language data. Install ben and eng or select an installed language."
        )
    words = _tesseract(gray, language, 6)
    if "ben" in language:
        words.extend(_missed_lines(gray, language, tuple(words)))
    return words


def _tesseract(gray, language, psm):
    try:
        result = subprocess.run(
            [
                "tesseract",
                "stdin",
                "stdout",
                "-l",
                language,
                "--psm",
                str(psm),
                "-c",
                "tessedit_create_tsv=1",
            ],
            input=cv2.imencode(".png", gray)[1].tobytes(),
            capture_output=True,
            check=True,
            timeout=60 if psm == 6 else 5,
            env={**os.environ, "OMP_THREAD_LIMIT": "2"},
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise EngineError(
            "Tesseract failed or timed out. Try a smaller, clearer page."
        ) from exc
    words = []
    for row in result.stdout.decode("utf-8").splitlines():
        cols = row.split("\t", 11)
        if len(cols) != 12 or cols[0] != "5" or not cols[-1].strip():
            continue
        x, y, w, h = map(int, cols[6:10])
        words.append(
            Word(cols[-1].strip(), (x, y, x + w, y + h), round(float(cols[10]), 1))
        )
    return words


def _missed_lines(gray, language, words):
    """Retry isolated bands of ink that block segmentation skipped entirely."""
    height, width = gray.shape
    _, ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    active = np.flatnonzero(np.count_nonzero(ink, axis=1) >= max(3, width // 500))
    if not active.size:
        return
    # Join detached vowel marks, but keep separate lines independent.
    bands = np.split(active, np.flatnonzero(np.diff(active) > 6) + 1)
    attempts = 0
    for band in bands:
        top, bottom = int(band[0]), int(band[-1]) + 1
        h = bottom - top
        if h < 10 or h > min(180, height // 3):
            continue
        if any(word.box[1] < bottom and word.box[3] > top for word in words):
            continue
        strip = ink[top:bottom]
        cols = np.flatnonzero(strip.any(axis=0))
        left, right = int(cols[0]), int(cols[-1]) + 1
        density = np.count_nonzero(strip) / (h * (right - left))
        if right - left < h or not 0.025 <= density <= 0.60:
            continue

        # Bound subprocess work on noisy photos. Use a single-line layout with a
        # white margin and undo both scaling and padding on the returned boxes.
        if attempts >= 4:
            break
        attempts += 1
        pad = 14
        crop = gray[top:bottom, left:right]
        scale = min(2.0, max(0.5, 42 / h))
        line = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        sy, sx = line.shape[0] / h, line.shape[1] / (right - left)
        padded = cv2.copyMakeBorder(
            line, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255
        )
        for word in _tesseract(padded, language, 7):
            x, y, r, b = word.box
            box = (
                max(left, left + int((x - pad) / sx)),
                max(top, top + int((y - pad) / sy)),
                min(right, left + int(np.ceil((r - pad) / sx))),
                min(bottom, top + int(np.ceil((b - pad) / sy))),
            )
            if box[0] < box[2] and box[1] < box[3]:
                yield Word(word.text, box, word.confidence)


@lru_cache(maxsize=1)
def paddle_engine():
    os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "True"
    from paddleocr import PaddleOCR

    return PaddleOCR(
        text_detection_model_dir=os.environ["BL_DET"],
        text_recognition_model_dir=os.environ["BL_REC"],
        text_detection_model_name=os.environ["BL_DET_NAME"],
        text_recognition_model_name=os.environ["BL_REC_NAME"],
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
        device="cpu",
    )


def paddle(gray):
    words = []
    for result in paddle_engine().predict(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)):
        for text, score, poly in zip(
            result["rec_texts"], result["rec_scores"], result["rec_polys"], strict=True
        ):
            x, y, w, h = cv2.boundingRect(np.asarray(poly, np.int32))
            if text.strip():
                words.append(
                    Word(
                        text.strip(), (x, y, x + w, y + h), round(float(score) * 100, 1)
                    )
                )
    return words


@lru_cache(maxsize=1)
def handwriting_engine():
    os.environ["HF_HUB_OFFLINE"] = "1"
    from transformers import TrOCRProcessor, VisionEncoderDecoderModel

    path = os.environ["BL_TROCR"]
    processor = TrOCRProcessor.from_pretrained(path, local_files_only=True)
    model = VisionEncoderDecoderModel.from_pretrained(
        path, local_files_only=True, use_safetensors=True
    ).eval()
    return processor, model


def recognize(gray, engine, language):
    if engine == "tesseract":
        return printed(gray, language)
    if not configured().get(engine):
        raise EngineError(
            "This engine requires local model files. See the setup instructions."
        )
    try:
        if engine == "paddle":
            return paddle(gray)
        import torch

        processor, model = handwriting_engine()
        pixels = processor(
            images=Image.fromarray(gray).convert("RGB"), return_tensors="pt"
        ).pixel_values
        with torch.inference_mode():
            tokens = model.generate(pixels, max_new_tokens=128)
        text = processor.batch_decode(tokens, skip_special_tokens=True)[0].strip()
        return [Word(text, (0, 0, gray.shape[1], gray.shape[0]), None)] if text else []
    except Exception as exc:
        raise EngineError(
            "Could not run the local model. Check its format, name and dependencies."
        ) from exc
