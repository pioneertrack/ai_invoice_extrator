"""OCR helper tests that do not require PaddleOCR to be installed."""

from __future__ import annotations

from invoice_ai.pdf.ocr import is_ocr_available, lines_from_paddle_result


def test_lines_from_paddleocr_v2_layout() -> None:
    raw = [
        [
            [[[10, 20], [80, 20], [80, 40], [10, 40]], ("ABC Supply", 0.98)],
            [[[10, 50], [90, 50], [90, 70], [10, 70]], ("INV-1023", 0.91)],
        ]
    ]
    lines = lines_from_paddle_result(raw)
    assert [item[2] for item in lines] == ["ABC Supply", "INV-1023"]
    assert lines[0][3] == 0.98


def test_is_ocr_available_does_not_raise() -> None:
    assert is_ocr_available() in {True, False}
