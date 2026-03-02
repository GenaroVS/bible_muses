from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from biblical_muses.bible.storage import load_chapter, load_books
from biblical_muses.bible.osis import is_valid_osis_book
from biblical_muses.commentary.admin_storage import (
    list_commentary_for_verse,
    list_commentators,
    list_extraction_doc_ids,
    load_commentator,
    load_extraction_bundle,
)
from biblical_muses.commentary.source_view import (
    load_source_after,
    load_source_before,
    load_source_window,
)


app = FastAPI(title="Biblical Muses API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/bible/books")
def bible_books() -> dict:
    books = load_books("eng-web-c")
    return {
        "bible_id": "eng-web-c",
        "books": [
            {"osis": b.osis, "name": b.name, "chapters": b.chapters} for b in books
        ],
    }


@app.get("/bible/{book}/{chapter}")
def bible_chapter(book: str, chapter: int) -> dict:
    try:
        verses = load_chapter(book, chapter, "eng-web-c")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Chapter not found")
    return {
        "bible_id": "eng-web-c",
        "book": book,
        "chapter": chapter,
        "verses": [
            {
                "osis": v.osis,
                "verse": v.verse,
                "text": v.text,
                "paragraph_start": v.paragraph_start,
            }
            for v in verses
        ],
    }


@app.get("/admin/commentators")
def admin_commentators() -> dict:
    return {"commentators": list_commentators()}


@app.get("/admin/commentators/{commentator_id}")
def admin_commentator(commentator_id: str) -> dict:
    try:
        return load_commentator(commentator_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Commentator not found")


@app.get("/admin/extractions")
def admin_extractions() -> dict:
    return {"doc_ids": list_extraction_doc_ids()}


@app.get("/admin/extractions/{doc_id}")
def admin_extraction(doc_id: str) -> dict:
    try:
        return load_extraction_bundle(doc_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Extraction not found")


@app.get("/commentary/{book}/{chapter}/{verse}")
def commentary_for_verse(book: str, chapter: int, verse: int) -> dict:
    if not is_valid_osis_book(book):
        raise HTTPException(status_code=400, detail=f"Invalid OSIS book: {book}")
    if chapter < 1 or verse < 1:
        raise HTTPException(status_code=400, detail="Chapter and verse must be >= 1")

    osis = f"{book}.{chapter}.{verse}"
    return {
        "osis": osis,
        "results": list_commentary_for_verse(osis),
    }


@app.get("/sources/{doc_id}/paragraphs/window")
def source_paragraph_window(
    doc_id: str,
    anchor: str,
    before: int = 20,
    after: int = 20,
    include_non_body: bool = False,
) -> dict:
    try:
        return load_source_window(doc_id, anchor, before, after, include_non_body)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Source not found")


@app.get("/sources/{doc_id}/paragraphs/before")
def source_paragraphs_before(
    doc_id: str,
    cursor: str,
    limit: int = 20,
    include_non_body: bool = False,
) -> dict:
    try:
        return load_source_before(doc_id, cursor, limit, include_non_body)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Source not found")


@app.get("/sources/{doc_id}/paragraphs/after")
def source_paragraphs_after(
    doc_id: str,
    cursor: str,
    limit: int = 20,
    include_non_body: bool = False,
) -> dict:
    try:
        return load_source_after(doc_id, cursor, limit, include_non_body)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Source not found")
