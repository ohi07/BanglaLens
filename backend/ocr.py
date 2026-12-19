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
    try:
        result = subprocess.run(
            [
                "tesseract",
                "stdin",
                "stdout",
                "-l",
                language,
                "--psm",
                "6",
                "-c",
                "tessedit_create_tsv=1",
            ],
            input=cv2.imencode(".png", gray)[1].tobytes(),
            capture_output=True,
            check=True,
            timeout=60,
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
