"""GUI smoke test. Does not process invoices."""

from __future__ import annotations

import pytest

pytest.importorskip("customtkinter")

from invoice_ai.config.settings import Settings
from invoice_ai.gui.main_window import InvoiceExtractorApp


def test_main_window_builds(tmp_path) -> None:
    settings = Settings(input_directory=tmp_path / "in", output_directory=tmp_path / "out")
    settings.ensure_directories()
    app = InvoiceExtractorApp(settings=settings)
    try:
        app.update_idletasks()
        assert app.title() == "AI Invoice Extractor"
        assert app.process_button.cget("text") == "PROCESS INVOICES"
    finally:
        app.destroy()
