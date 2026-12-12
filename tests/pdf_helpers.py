"""Helpers to build small PDF fixtures with PyMuPDF."""

from __future__ import annotations

from pathlib import Path


def write_text_pdf(path: Path, pages: list[str]) -> Path:
    import pymupdf

    document = pymupdf.open()
    try:
        for page_text in pages:
            page = document.new_page(width=612, height=792)
            page.insert_text((72, 72), page_text, fontsize=11)
        document.save(path)
    finally:
        document.close()
    return path


def write_blank_pdf(path: Path, page_count: int = 1) -> Path:
    import pymupdf

    document = pymupdf.open()
    try:
        for _ in range(page_count):
            document.new_page(width=612, height=792)
        document.save(path)
    finally:
        document.close()
    return path


def write_table_pdf(path: Path) -> Path:
    """Draw a simple lined table so pdfplumber can detect cells."""
    import pymupdf

    document = pymupdf.open()
    try:
        page = document.new_page(width=612, height=792)
        left, top = 72, 120
        col_w, row_h = 140, 24
        cols = 4
        rows = 3
        headers = ["Description", "Qty", "Unit Price", "Line Total"]
        data = [
            ["Product A", "10", "15.00", "150.00"],
            ["Product B", "2", "20.00", "40.00"],
        ]

        for r in range(rows + 1):
            y = top + r * row_h
            page.draw_line((left, y), (left + cols * col_w, y), color=(0, 0, 0), width=0.8)
        for c in range(cols + 1):
            x = left + c * col_w
            page.draw_line((x, top), (x, top + rows * row_h), color=(0, 0, 0), width=0.8)

        def cell_origin(row: int, col: int) -> tuple[float, float]:
            return (left + col * col_w + 6, top + row * row_h + 7)

        for col, header in enumerate(headers):
            page.insert_text(cell_origin(0, col), header, fontsize=9)
        for row_index, row in enumerate(data, start=1):
            for col, value in enumerate(row):
                page.insert_text(cell_origin(row_index, col), value, fontsize=9)

        page.insert_text((72, 72), "INVOICE INV-TABLE-1\nVendor: Table Supply Co.", fontsize=11)
        document.save(path)
    finally:
        document.close()
    return path
