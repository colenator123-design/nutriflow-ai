from __future__ import annotations

import argparse
from pathlib import Path

from app.db import initialize_database
from app.document_service import import_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description="Import a nutrition PDF into NutriFlow")
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    if not args.pdf.is_file():
        raise SystemExit(f"File not found: {args.pdf}")
    initialize_database()
    result = import_pdf(args.pdf)
    print(
        f"Imported {result['source_name']}: "
        f"{result['pages']} pages, {result['chunks']} chunks"
    )


if __name__ == "__main__":
    main()

