from __future__ import annotations

from biblical_muses.commentary.commentators import (
    commentator_id_from_name,
    register_commentator_source,
)
from biblical_muses.commentary.pdf_extract import extract_pages_text_from_pdf
from biblical_muses.commentary.pipeline import ingest_page_texts, ingest_pdf
from biblical_muses.commentary.refs import ReferenceMatch, extract_references

__all__ = [
    "ReferenceMatch",
    "commentator_id_from_name",
    "extract_references",
    "extract_pages_text_from_pdf",
    "ingest_page_texts",
    "ingest_pdf",
    "register_commentator_source",
]
