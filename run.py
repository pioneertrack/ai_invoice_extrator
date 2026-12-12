"""Launch AI Invoice Extractor (used by PyInstaller and double-click runs)."""

from invoice_ai.app import main

if __name__ == "__main__":
    raise SystemExit(main())
