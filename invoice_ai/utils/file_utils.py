"""Filesystem helpers for invoice folders and PDF discovery."""

from __future__ import annotations

import os
from pathlib import Path


PDF_EXTENSIONS = {".pdf"}


def ensure_directory(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_pdf_files(folder: Path) -> list[Path]:
    """Return PDF files in *folder* (non-recursive), sorted by name."""
    if not folder.is_dir():
        return []
    files = [
        path
        for path in folder.iterdir()
        if path.is_file() and path.suffix.lower() in PDF_EXTENSIONS
    ]
    return sorted(files, key=lambda item: item.name.lower())


def open_path(path: Path) -> None:
    """Open a file or folder with the Windows default handler."""
    resolved = path.resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"Path does not exist: {resolved}")
    os.startfile(resolved)  # type: ignore[attr-defined]


def open_folder(path: Path) -> None:
    """Open a folder in Windows Explorer."""
    resolved = path.resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"Folder does not exist: {resolved}")
    os.startfile(resolved)  # type: ignore[attr-defined]
