from __future__ import annotations

import argparse
from pathlib import Path

from biblical_muses.commentary.commentators import register_commentator_source
from biblical_muses.commentary.pipeline import ingest_pdf
from biblical_muses.paths import data_dir


def _default_doc_id(pdf_path: Path) -> str:
    return pdf_path.stem.lower().replace(" ", "-")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Ingest OCR PDF commentary into JSON artifacts"
    )
    parser.add_argument("pdf_path", type=Path, help="Path to OCR PDF")
    parser.add_argument("--doc-id", type=str, default=None, help="Document ID")
    parser.add_argument(
        "--commentator-name",
        type=str,
        required=True,
        help="Commentator name (required)",
    )
    parser.add_argument(
        "--commentator-title",
        type=str,
        default="commentator",
        help="Commentator title (default: commentator)",
    )
    parser.add_argument(
        "--source-name",
        type=str,
        required=True,
        help="Human-readable source name (required)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Output directory (default: app/data/extractions/{doc_id})",
    )
    parser.add_argument(
        "--filter-non-body",
        action="store_true",
        help="Apply heuristic filtering for probable header/footer blocks",
    )
    args = parser.parse_args(argv)

    pdf_path: Path = args.pdf_path
    if not pdf_path.exists():
        raise SystemExit("PDF not found: {}".format(pdf_path))

    doc_id = args.doc_id or _default_doc_id(pdf_path)
    out_dir = args.out_dir or (data_dir() / "extractions" / doc_id)

    ingest_pdf(
        doc_id=doc_id,
        pdf_path=pdf_path,
        out_dir=out_dir,
        filter_non_body=args.filter_non_body,
        commentator_name=args.commentator_name,
        commentator_title=args.commentator_title,
        source_name=args.source_name,
    )
    register_commentator_source(args.commentator_name, args.commentator_title, doc_id)
    print("Ingested {} -> {}".format(pdf_path, out_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
