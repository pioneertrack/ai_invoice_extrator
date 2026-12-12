"""Tests for PDF discovery helpers."""

from __future__ import annotations

from pathlib import Path

from invoice_ai.utils.file_utils import list_pdf_files


def test_list_pdf_files_ignores_non_pdf(tmp_path: Path) -> None:
    (tmp_path / "a.pdf").write_bytes(b"%PDF-1.4")
    (tmp_path / "b.PDF").write_bytes(b"%PDF-1.4")
    (tmp_path / "notes.txt").write_text("nope", encoding="utf-8")
    (tmp_path / "nested").mkdir()
    (tmp_path / "nested" / "hidden.pdf").write_bytes(b"%PDF-1.4")

    found = list_pdf_files(tmp_path)
    names = [path.name.lower() for path in found]
    assert names == ["a.pdf", "b.pdf"]


def test_list_pdf_files_missing_folder(tmp_path: Path) -> None:
    assert list_pdf_files(tmp_path / "missing") == []
