"""AI Invoice Extractor entry point.

All processing is local. Invoice files are not uploaded anywhere.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from invoice_ai.config.settings import load_settings
from invoice_ai.processing.invoice_processor import InvoiceProcessor
from invoice_ai.utils.logging_config import setup_logging

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extract structured invoice data locally. No data leaves this computer."
    )
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Run in the terminal instead of opening the Windows GUI",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Folder containing PDF invoices (default: ./input)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Folder for CSV files (default: ./output)",
    )
    return parser


def run_cli(input_folder: Path, output_folder: Path) -> int:
    settings = load_settings()
    settings.input_directory = input_folder
    settings.output_directory = output_folder
    settings.ensure_directories()
    setup_logging(settings.logs_directory)

    processor = InvoiceProcessor(settings)
    result = processor.process_folder(input_folder, output_folder)
    if result.stopped_reason and not result.invoices:
        print(result.stopped_reason)
        return 1

    print(f"Processed: {result.total}")
    print(f"Successful: {result.successful}")
    print(f"Review required: {result.review_required}")
    print(f"Errors: {result.errors}")
    for name, path in result.output_files.items():
        print(f"{name}: {path}")
    if result.stopped_reason:
        print(result.stopped_reason)
    print("Invoice documents were processed locally and were not uploaded.")
    return 0 if result.errors == 0 else 1


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = load_settings()
    if args.input is not None:
        settings.input_directory = args.input
    if args.output is not None:
        settings.output_directory = args.output
    settings.ensure_directories()

    if args.cli:
        return run_cli(settings.resolved_input_directory, settings.resolved_output_directory)

    from invoice_ai.gui.main_window import run_app

    run_app(settings)
    return 0


if __name__ == "__main__":
    sys.exit(main())
