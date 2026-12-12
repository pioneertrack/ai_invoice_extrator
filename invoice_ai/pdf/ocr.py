"""Local PaddleOCR fallback for scanned / image-only PDFs."""

from __future__ import annotations

import logging
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from invoice_ai.pdf.extractor import normalize_text
from invoice_ai.utils.logging_config import log_stage_error

logger = logging.getLogger(__name__)


class OcrError(RuntimeError):
    """Raised when local OCR cannot be completed."""


@dataclass
class OcrResult:
    text: str
    page_count: int
    error_message: str | None = None
    average_confidence: float | None = None

    @property
    def ok(self) -> bool:
        return self.error_message is None and bool(self.text.strip())


def is_ocr_available() -> bool:
    try:
        import paddleocr  # noqa: F401
    except ImportError:
        return False
    return True


def ocr_pdf(pdf_path: Path, max_chars: int = 24_000) -> OcrResult:
    """OCR each PDF page locally. Failures are returned, not raised."""
    path = Path(pdf_path)
    logger.info("OCR: %s", path.name)

    if not is_ocr_available():
        message = "PaddleOCR is not installed"
        log_stage_error(logger, path.name, "OCR", message)
        return OcrResult(text="", page_count=0, error_message=message)

    try:
        import pymupdf
    except ImportError:
        message = "PyMuPDF is required to render scanned PDF pages"
        log_stage_error(logger, path.name, "OCR", message)
        return OcrResult(text="", page_count=0, error_message=message)

    try:
        engine = _get_engine()
    except Exception as exc:
        message = f"PaddleOCR failed to start: {exc}"
        log_stage_error(logger, path.name, "OCR", message)
        return OcrResult(text="", page_count=0, error_message=message)

    try:
        document = pymupdf.open(path)
    except Exception as exc:
        message = f"Could not open PDF for OCR: {exc}"
        log_stage_error(logger, path.name, "OCR", message)
        return OcrResult(text="", page_count=0, error_message=message)

    sections: list[str] = []
    confidences: list[float] = []
    try:
        with tempfile.TemporaryDirectory(prefix="invoice_ocr_") as tmp:
            tmp_dir = Path(tmp)
            for index, page in enumerate(document, start=1):
                image_path = tmp_dir / f"page_{index:03d}.png"
                pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                pixmap.save(image_path)
                page_text, page_conf = _ocr_image(engine, image_path)
                if page_text:
                    sections.append(f"=== PAGE {index} ===\n{page_text}")
                confidences.extend(page_conf)
    except Exception as exc:
        message = f"PaddleOCR failed: {exc}"
        log_stage_error(logger, path.name, "OCR", message)
        return OcrResult(text="", page_count=document.page_count, error_message=message)
    finally:
        document.close()

    combined = normalize_text("\n\n".join(sections))
    if len(combined) > max_chars:
        combined = combined[:max_chars].rstrip() + "\n[TRUNCATED]"

    if not combined:
        message = "PaddleOCR returned no text"
        log_stage_error(logger, path.name, "OCR", message)
        return OcrResult(text="", page_count=len(sections), error_message=message)

    average = sum(confidences) / len(confidences) if confidences else None
    logger.info("OCR complete: %s (chars=%s)", path.name, len(combined))
    return OcrResult(
        text=combined,
        page_count=len(sections),
        average_confidence=average,
    )


_ENGINE: Any = None


def _get_engine() -> Any:
    global _ENGINE
    if _ENGINE is not None:
        return _ENGINE

    from paddleocr import PaddleOCR

    try:
        _ENGINE = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
    except TypeError:
        _ENGINE = PaddleOCR(lang="en")
    return _ENGINE


def _ocr_image(engine: Any, image_path: Path) -> tuple[str, list[float]]:
    if hasattr(engine, "ocr"):
        raw = engine.ocr(str(image_path), cls=True)
    else:
        raw = engine.predict(str(image_path))
    lines = lines_from_paddle_result(raw)
    lines.sort(key=lambda item: (round(item[0], 1), round(item[1], 1)))
    text = "\n".join(item[2] for item in lines if item[2])
    confidences = [item[3] for item in lines if item[3] is not None]
    return text, confidences


def lines_from_paddle_result(result: Any) -> list[tuple[float, float, str, float | None]]:
    """Normalize PaddleOCR 2.x/3.x output to (y, x, text, confidence)."""
    lines: list[tuple[float, float, str, float | None]] = []
    if result is None:
        return lines

    if isinstance(result, list) and result and isinstance(result[0], dict):
        for item in result:
            texts = item.get("rec_texts") or item.get("text") or []
            scores = item.get("rec_scores") or item.get("score") or []
            polys = item.get("rec_polys") or item.get("dt_polys") or []
            if isinstance(texts, str):
                texts = [texts]
            for index, text in enumerate(texts):
                conf = scores[index] if index < len(scores) else None
                y_val, x_val = 0.0, 0.0
                if index < len(polys) and polys[index] is not None:
                    y_val, x_val = _box_origin(polys[index])
                lines.append((y_val, x_val, str(text), _as_conf(conf)))
        return lines

    pages = result if isinstance(result, list) else [result]
    for page in pages:
        if not page:
            continue
        if isinstance(page, list):
            detections = page
        else:
            detections = [page]
        for detection in detections:
            parsed = _parse_detection(detection)
            if parsed is not None:
                lines.append(parsed)
    return lines


def _parse_detection(detection: Any) -> tuple[float, float, str, float | None] | None:
    if detection is None:
        return None
    if isinstance(detection, (list, tuple)) and len(detection) >= 2:
        box, payload = detection[0], detection[1]
        text = ""
        conf: float | None = None
        if isinstance(payload, (list, tuple)) and payload:
            text = str(payload[0])
            if len(payload) > 1:
                conf = _as_conf(payload[1])
        elif isinstance(payload, str):
            text = payload
        y_val, x_val = _box_origin(box)
        return (y_val, x_val, text, conf)
    return None


def _box_origin(box: Any) -> tuple[float, float]:
    try:
        points = list(box)
        xs = [float(point[0]) for point in points]
        ys = [float(point[1]) for point in points]
        return (min(ys), min(xs))
    except Exception:
        return (0.0, 0.0)


def _as_conf(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
