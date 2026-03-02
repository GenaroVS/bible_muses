# Biblical Muses Code Walkthrough

*2026-03-02T06:07:33Z by Showboat 0.6.1*
<!-- showboat-id: ee8f6f06-ea4f-48cd-8471-7aa2ace8fc79 -->

This walkthrough follows the runtime path of the project from data ingestion to API responses and finally the React UI.

Linear plan:
1) Orient to repository shape and responsibilities.
2) Follow backend entry points and API routing.
3) Dive into Bible ingestion/import and read-storage flow.
4) Dive into commentary ingestion (PDF -> paragraphs/refs/indexes).
5) Explain source window pagination and admin/query helpers.
6) Walk through frontend URL/state flow, data fetching, and source-view interactions.
7) Close with tests that lock behavior.

The focus is "how the system works end-to-end" rather than just listing files.

```bash
ls app && ls app/biblical_muses && ls app/biblical_muses/commentary && ls web/src
```

```output
README.md
biblical_muses
data
eng-web-c_html.zip
eng-web-c_html.zip:Zone.Identifier
main.py
pyproject.toml
tests
uv.lock
__init__.py
__pycache__
api
bible
commentary
paths.py
__init__.py
__pycache__
admin_storage.py
commentators.py
ingest_pdf.py
pdf_extract.py
pipeline.py
refs.py
source_view.py
App.tsx
api.ts
main.tsx
style.css
types.ts
vite-env.d.ts
```

Architecture at a glance:
- `app/biblical_muses/bible/*` handles canonical metadata, import from `eng-web-c` HTML zip, and JSON chapter storage reads.
- `app/biblical_muses/commentary/*` handles PDF text extraction, paragraph/footnote/reference indexing, and source browsing helpers.
- `app/biblical_muses/api/main.py` is the HTTP surface that wires both domains.
- `web/src/*` is a React reader that consumes `/bible`, `/commentary`, and `/sources` APIs.
- `app/tests/*` validates parsing, ingestion, API contracts, and pagination behavior.

```bash
sed -n '1,220p' app/biblical_muses/api/main.py
```

```output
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
```

Backend HTTP entrypoint:
- FastAPI app is a thin orchestration layer; most business logic lives in `bible/*` and `commentary/*` modules.
- CORS allows the Vite frontend at `http://localhost:5173`.
- Error mapping is explicit: parse/validation issues become HTTP 400, missing data becomes 404.
- `/bible/*` serves pre-imported chapter JSON.
- `/commentary/{book}/{chapter}/{verse}` translates an OSIS key into ranked paragraph hits.
- `/sources/*` supports anchored source reading with pagination before/after a paragraph cursor.
- `/admin/*` exposes raw extraction/commentator artifacts for inspection.

```bash
sed -n '1,200p' app/biblical_muses/paths.py && sed -n '1,220p' app/biblical_muses/bible/storage.py
```

```output
from __future__ import annotations

from pathlib import Path


def app_root() -> Path:
    """Returns the backend project root (the /app directory)."""
    return Path(__file__).resolve().parents[1]


def data_dir() -> Path:
    return app_root() / "data"


def bible_dir(bible_id: str) -> Path:
    return data_dir() / "bibles" / bible_id


def commentators_dir() -> Path:
    return data_dir() / "commentators"
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List

from biblical_muses.bible.osis import is_valid_osis_book
from biblical_muses.paths import bible_dir


@dataclass(frozen=True)
class BibleBook:
    osis: str
    name: str
    chapters: int


@dataclass(frozen=True)
class BibleVerse:
    osis: str
    book: str
    chapter: int
    verse: int
    text: str
    paragraph_start: bool = False


def load_books(bible_id: str = "eng-web-c") -> List[BibleBook]:
    path = bible_dir(bible_id) / "books.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    out: List[BibleBook] = []
    for b in data.get("books", []):
        out.append(
            BibleBook(osis=b["osis"], name=b["name"], chapters=int(b["chapters"]))
        )
    return out


def load_chapter(
    book: str, chapter: int, bible_id: str = "eng-web-c"
) -> List[BibleVerse]:
    if not is_valid_osis_book(book):
        raise ValueError(f"Invalid OSIS book: {book}")

    path = bible_dir(bible_id) / "chapters" / book / f"{chapter}.json"
    items: List[Dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    return [
        BibleVerse(
            osis=i["osis"],
            book=i["book"],
            chapter=int(i["chapter"]),
            verse=int(i["verse"]),
            text=i["text"],
            paragraph_start=bool(i.get("paragraph_start", False)),
        )
        for i in items
    ]
```

Data location and read model:
- `paths.py` centralizes filesystem roots (`app/data/...`) so ingestion and API code stay path-consistent.
- Bible reads are intentionally simple: deserialize JSON into dataclasses (`BibleBook`, `BibleVerse`) and return typed objects.
- `load_chapter` validates OSIS book names before reading files, which is why API can turn bad books into deterministic 400 responses.

```bash
sed -n '1,120p' app/biblical_muses/bible/osis.py
```

```output
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class OsisBook:
    osis: str
    display: str
    paratext: str
    order: int


# Canon order for the set we expect from eng-web-c (includes EsthGr and DanGr).
# Paratext IDs are used in the eng-web-c HTML filenames (e.g., JHN03.htm).
BOOKS: List[OsisBook] = [
    OsisBook("Gen", "Genesis", "GEN", 10),
    OsisBook("Exod", "Exodus", "EXO", 20),
    OsisBook("Lev", "Leviticus", "LEV", 30),
    OsisBook("Num", "Numbers", "NUM", 40),
    OsisBook("Deut", "Deuteronomy", "DEU", 50),
    OsisBook("Josh", "Joshua", "JOS", 60),
    OsisBook("Judg", "Judges", "JDG", 70),
    OsisBook("Ruth", "Ruth", "RUT", 80),
    OsisBook("1Sam", "1 Samuel", "1SA", 90),
    OsisBook("2Sam", "2 Samuel", "2SA", 100),
    OsisBook("1Kgs", "1 Kings", "1KI", 110),
    OsisBook("2Kgs", "2 Kings", "2KI", 120),
    OsisBook("1Chr", "1 Chronicles", "1CH", 130),
    OsisBook("2Chr", "2 Chronicles", "2CH", 140),
    OsisBook("Ezra", "Ezra", "EZR", 150),
    OsisBook("Neh", "Nehemiah", "NEH", 160),
    OsisBook("Tob", "Tobit", "TOB", 165),
    OsisBook("Jdt", "Judith", "JDT", 170),
    OsisBook("Esth", "Esther", "EST", 175),
    OsisBook("EsthGr", "Esther (Greek)", "ESG", 176),
    OsisBook("1Macc", "1 Maccabees", "1MA", 180),
    OsisBook("2Macc", "2 Maccabees", "2MA", 190),
    OsisBook("Job", "Job", "JOB", 200),
    OsisBook("Ps", "Psalms", "PSA", 210),
    OsisBook("Prov", "Proverbs", "PRO", 220),
    OsisBook("Eccl", "Ecclesiastes", "ECC", 230),
    OsisBook("Song", "Song of Solomon", "SNG", 240),
    OsisBook("Wis", "Wisdom", "WIS", 245),
    OsisBook("Sir", "Sirach", "SIR", 250),
    OsisBook("Isa", "Isaiah", "ISA", 260),
    OsisBook("Jer", "Jeremiah", "JER", 270),
    OsisBook("Lam", "Lamentations", "LAM", 280),
    OsisBook("Bar", "Baruch", "BAR", 285),
    OsisBook("Ezek", "Ezekiel", "EZK", 290),
    OsisBook("Dan", "Daniel", "DAN", 300),
    OsisBook("DanGr", "Daniel (Greek)", "DAG", 301),
    OsisBook("Hos", "Hosea", "HOS", 310),
    OsisBook("Joel", "Joel", "JOL", 320),
    OsisBook("Amos", "Amos", "AMO", 330),
    OsisBook("Obad", "Obadiah", "OBA", 340),
    OsisBook("Jonah", "Jonah", "JON", 350),
    OsisBook("Mic", "Micah", "MIC", 360),
    OsisBook("Nah", "Nahum", "NAM", 370),
    OsisBook("Hab", "Habakkuk", "HAB", 380),
    OsisBook("Zeph", "Zephaniah", "ZEP", 390),
    OsisBook("Hag", "Haggai", "HAG", 400),
    OsisBook("Zech", "Zechariah", "ZEC", 410),
    OsisBook("Mal", "Malachi", "MAL", 420),
    OsisBook("Matt", "Matthew", "MAT", 500),
    OsisBook("Mark", "Mark", "MRK", 510),
    OsisBook("Luke", "Luke", "LUK", 520),
    OsisBook("John", "John", "JHN", 530),
    OsisBook("Acts", "Acts", "ACT", 540),
    OsisBook("Rom", "Romans", "ROM", 550),
    OsisBook("1Cor", "1 Corinthians", "1CO", 560),
    OsisBook("2Cor", "2 Corinthians", "2CO", 570),
    OsisBook("Gal", "Galatians", "GAL", 580),
    OsisBook("Eph", "Ephesians", "EPH", 590),
    OsisBook("Phil", "Philippians", "PHP", 600),
    OsisBook("Col", "Colossians", "COL", 610),
    OsisBook("1Thess", "1 Thessalonians", "1TH", 620),
    OsisBook("2Thess", "2 Thessalonians", "2TH", 630),
    OsisBook("1Tim", "1 Timothy", "1TI", 640),
    OsisBook("2Tim", "2 Timothy", "2TI", 650),
    OsisBook("Titus", "Titus", "TIT", 660),
    OsisBook("Phlm", "Philemon", "PHM", 670),
    OsisBook("Heb", "Hebrews", "HEB", 680),
    OsisBook("Jas", "James", "JAS", 690),
    OsisBook("1Pet", "1 Peter", "1PE", 700),
    OsisBook("2Pet", "2 Peter", "2PE", 710),
    OsisBook("1John", "1 John", "1JN", 720),
    OsisBook("2John", "2 John", "2JN", 730),
    OsisBook("3John", "3 John", "3JN", 740),
    OsisBook("Jude", "Jude", "JUD", 750),
    OsisBook("Rev", "Revelation", "REV", 760),
]


PARATEXT_TO_OSIS: Dict[str, OsisBook] = {b.paratext: b for b in BOOKS}
OSIS_TO_BOOK: Dict[str, OsisBook] = {b.osis: b for b in BOOKS}


def osis_from_paratext(paratext: str) -> Optional[str]:
    book = PARATEXT_TO_OSIS.get(paratext)
    return book.osis if book else None


def display_name(osis: str) -> str:
    book = OSIS_TO_BOOK.get(osis)
    return book.display if book else osis


def is_valid_osis_book(osis: str) -> bool:
    return osis in OSIS_TO_BOOK


def sort_books(osis_books: List[str]) -> List[str]:
    def key(b: str) -> int:
        meta = OSIS_TO_BOOK.get(b)
        return meta.order if meta else 10_000

    return sorted(osis_books, key=key)
```

```bash
sed -n '1,120p' app/biblical_muses/bible/import_eng_web_c.py
```

```output
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple, cast
from zipfile import ZipFile

from bs4 import BeautifulSoup
from bs4.element import NavigableString, Tag

from biblical_muses.bible.osis import display_name, osis_from_paratext, sort_books
from biblical_muses.paths import bible_dir


_CHAPTER_FILE_RE = re.compile(r"^([0-9A-Z]{3})(\d+)\.htm$")


def _normalize_text(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{2,}", "\n", text)
    return text.strip()


def _parse_verses_from_chapter_html(html: str) -> List[Tuple[int, str, bool]]:
    soup = BeautifulSoup(html, "lxml")
    main_el = soup.find("div", class_="main") or soup
    main = cast(Tag, main_el)

    # Remove inline footnote markers/popups so they don't pollute verse text.
    for a in main.select("a.notemark"):
        a.decompose()
    for span in main.select("span.popup"):
        span.decompose()

    verses: List[Tuple[int, str, bool]] = []
    current_num: Optional[int] = None
    current_para_start = False
    buf: List[str] = []

    def flush() -> None:
        nonlocal current_num, current_para_start
        if current_num is None:
            buf.clear()
            return
        text = _normalize_text("".join(buf))
        buf.clear()
        if text:
            verses.append((current_num, text, current_para_start))
        current_para_start = False

    paragraphs = main.find_all("div", class_="p")
    for p_idx, p_el in enumerate(paragraphs):
        p = cast(Tag, p_el)
        first_verse_in_paragraph = True
        for child in p.children:
            if (
                isinstance(child, Tag)
                and child.name == "span"
                and "verse" in (child.get("class") or [])
            ):
                flush()
                raw = child.get_text("", strip=True)
                m = re.search(r"(\d+)", raw)
                current_num = int(m.group(1)) if m else None
                current_para_start = p_idx > 0 and first_verse_in_paragraph
                first_verse_in_paragraph = False
                continue

            if current_num is None:
                continue

            if isinstance(child, NavigableString):
                buf.append(str(child).replace("\n", " "))
            elif isinstance(child, Tag):
                if child.name == "br":
                    buf.append("\n")
                else:
                    buf.append(child.get_text("", strip=False))

        flush()
        current_num = None

    # Deduplicate in case the HTML layout repeats verse numbers (shouldn't, but be defensive).
    seen: set[int] = set()
    out: List[Tuple[int, str, bool]] = []
    for n, t, paragraph_start in verses:
        if n in seen:
            continue
        seen.add(n)
        out.append((n, t, paragraph_start))
    return out


def _iter_chapter_files(zipf: ZipFile) -> Iterable[Tuple[str, str, int]]:
    """Yields (filename, osis_book, chapter_num) for chapter HTML pages."""
    for info in zipf.infolist():
        name = info.filename
        if "/" in name:
            continue
        m = _CHAPTER_FILE_RE.match(name)
        if not m:
            continue
        paratext = m.group(1)
        chapter = int(m.group(2))
        osis = osis_from_paratext(paratext)
        if not osis:
            # Unknown or extra content; skip for MVP.
            continue
        yield (name, osis, chapter)


def import_eng_web_c(zip_path: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "chapters").mkdir(parents=True, exist_ok=True)
```

```bash
sed -n '120,260p' app/biblical_muses/bible/import_eng_web_c.py
```

```output
    (out_dir / "chapters").mkdir(parents=True, exist_ok=True)

    books_chapters: Dict[str, set[int]] = {}
    chapter_payloads: Dict[Tuple[str, int], List[Dict[str, object]]] = {}
    files_seen = 0
    chapter_files_matched = 0
    unknown_paratext_skipped = 0
    empty_chapters_skipped = 0
    chapters_imported = 0
    verses_imported = 0
    unknown_paratext_ids: set[str] = set()

    with ZipFile(zip_path) as zipf:
        for info in zipf.infolist():
            files_seen += 1
            filename = info.filename

            if "/" in filename:
                continue

            match = _CHAPTER_FILE_RE.match(filename)
            if not match:
                continue

            chapter_files_matched += 1
            paratext = match.group(1)
            chapter = int(match.group(2))
            osis_book = osis_from_paratext(paratext)
            if not osis_book:
                unknown_paratext_skipped += 1
                unknown_paratext_ids.add(paratext)
                continue

            html_bytes = zipf.read(filename)
            html = html_bytes.decode("utf-8", errors="replace")

            verses = _parse_verses_from_chapter_html(html)
            if not verses:
                empty_chapters_skipped += 1
                continue

            chapters_imported += 1
            verses_imported += len(verses)

            books_chapters.setdefault(osis_book, set()).add(chapter)
            chapter_payloads[(osis_book, chapter)] = [
                {
                    "osis": f"{osis_book}.{chapter}.{verse_num}",
                    "book": osis_book,
                    "chapter": chapter,
                    "verse": verse_num,
                    "text": verse_text,
                    "paragraph_start": paragraph_start,
                }
                for verse_num, verse_text, paragraph_start in verses
            ]

    # Write chapters
    for (osis_book, chapter), payload in chapter_payloads.items():
        chapter_dir = out_dir / "chapters" / osis_book
        chapter_dir.mkdir(parents=True, exist_ok=True)
        chapter_path = chapter_dir / f"{chapter}.json"
        chapter_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    # Write books.json (ordered)
    books = []
    for osis_book in sort_books(list(books_chapters.keys())):
        chapters = sorted(books_chapters.get(osis_book, set()))
        if not chapters:
            continue
        books.append(
            {
                "osis": osis_book,
                "name": display_name(osis_book),
                "chapters": max(chapters),
            }
        )

    meta = {
        "bible_id": "eng-web-c",
        "source": "eng-web-c_html.zip",
        "imported_at": datetime.now(timezone.utc).isoformat(),
        "books": books,
    }
    (out_dir / "books.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(
        "Import summary: "
        f"files_seen={files_seen} "
        f"chapter_files_matched={chapter_files_matched} "
        f"chapters_imported={chapters_imported} "
        f"verses_imported={verses_imported} "
        f"unknown_paratext_skipped={unknown_paratext_skipped} "
        f"empty_chapters_skipped={empty_chapters_skipped}"
    )
    if unknown_paratext_ids:
        unknown_sample = ", ".join(sorted(unknown_paratext_ids)[:10])
        print(f"Unknown Paratext IDs (sample): {unknown_sample}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Import eng-web-c_html.zip into JSON chapter files"
    )
    parser.add_argument(
        "--zip",
        dest="zip_path",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "eng-web-c_html.zip",
        help="Path to eng-web-c_html.zip",
    )
    parser.add_argument(
        "--out",
        dest="out_dir",
        type=Path,
        default=bible_dir("eng-web-c"),
        help="Output directory (default: app/data/bibles/eng-web-c)",
    )
    args = parser.parse_args(argv)

    if not args.zip_path.exists():
        raise SystemExit(f"Zip not found: {args.zip_path}")

    import_eng_web_c(args.zip_path, args.out_dir)
    print(f"Imported eng-web-c into {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Bible import pipeline (one-time/occasional ETL):
- `osis.py` is the canonical translation table: Paratext filename prefix (e.g. `JHN`) -> OSIS book (`John`) plus display/order metadata.
- `_parse_verses_from_chapter_html` does the core HTML parsing:
  - strips inline note markers/popups,
  - tracks verse boundaries by `span.verse`,
  - preserves line breaks from `<br>` and marks paragraph boundaries via `paragraph_start`.
- `import_eng_web_c(...)` scans zip members, skips unknown/invalid files, parses chapter payloads, then writes:
  - `chapters/{OSIS}/{chapter}.json`
  - `books.json` with canon-sorted books and chapter counts.
- The CLI (`python -m biblical_muses.bible.import_eng_web_c`) is a wrapper around this ETL and prints import diagnostics.

```bash
sed -n '1,220p' app/biblical_muses/commentary/refs.py && sed -n '1,160p' app/biblical_muses/commentary/commentators.py && sed -n '1,200p' app/biblical_muses/commentary/pdf_extract.py
```

```output
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class ReferenceMatch:
    raw: str
    start_osis: str
    end_osis: str
    start_index: int
    end_index: int


BOOK_ALIASES: Dict[str, str] = {
    "gen": "Gen",
    "ex": "Exod",
    "exo": "Exod",
    "lev": "Lev",
    "num": "Num",
    "deut": "Deut",
    "mt": "Matt",
    "matt": "Matt",
    "mk": "Mark",
    "mrk": "Mark",
    "mark": "Mark",
    "lk": "Luke",
    "luk": "Luke",
    "luke": "Luke",
    "jn": "John",
    "jhn": "John",
    "john": "John",
    "acts": "Acts",
    "rom": "Rom",
    "1 cor": "1Cor",
    "1cor": "1Cor",
    "i cor": "1Cor",
    "7 cor": "1Cor",
    "2 cor": "2Cor",
    "2cor": "2Cor",
    "gal": "Gal",
    "eph": "Eph",
    "phil": "Phil",
    "php": "Phil",
    "col": "Col",
    "1 thess": "1Thess",
    "2 thess": "2Thess",
    "1 tim": "1Tim",
    "2 tim": "2Tim",
    "tit": "Titus",
    "phlm": "Phlm",
    "heb": "Heb",
    "jas": "Jas",
    "1 pet": "1Pet",
    "2 pet": "2Pet",
    "1 jn": "1John",
    "2 jn": "2John",
    "3 jn": "3John",
    "jude": "Jude",
    "rev": "Rev",
}


_BOOK_PATTERN = "|".join(
    sorted((re.escape(alias) for alias in BOOK_ALIASES), key=len, reverse=True)
)

_REFERENCE_RE = re.compile(
    r"(?i)(?:\bcf\.?\s*)?(?P<book>(?:"
    + _BOOK_PATTERN
    + r"))\s+(?P<chapter>\d+)\s*:\s*(?P<vstart>\d+)(?:\s*[-\u2013]\s*(?P<vend>\d+))?"
)


def _normalize_book(raw_book: str) -> str:
    return re.sub(r"\s+", " ", raw_book.strip().lower())


def extract_references(text: str) -> List[ReferenceMatch]:
    refs: List[ReferenceMatch] = []

    for match in _REFERENCE_RE.finditer(text):
        raw_book = _normalize_book(match.group("book"))
        osis_book = BOOK_ALIASES.get(raw_book)
        if not osis_book:
            continue

        chapter = int(match.group("chapter"))
        verse_start = int(match.group("vstart"))
        verse_end = int(match.group("vend") or verse_start)
        if verse_end < verse_start:
            verse_start, verse_end = verse_end, verse_start

        refs.append(
            ReferenceMatch(
                raw=match.group(0),
                start_osis="{}.{}.{}".format(osis_book, chapter, verse_start),
                end_osis="{}.{}.{}".format(osis_book, chapter, verse_end),
                start_index=match.start(),
                end_index=match.end(),
            )
        )

    return refs
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List

from biblical_muses.paths import commentators_dir


def commentator_id_from_name(name: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", name.strip().lower())
    normalized = normalized.strip("-")
    if not normalized:
        raise ValueError("Commentator name cannot be empty")
    return normalized


def register_commentator_source(
    commentator_name: str,
    commentator_title: str,
    doc_id: str,
    index_dir: Path | None = None,
) -> Path:
    cid = commentator_id_from_name(commentator_name)
    root = index_dir or commentators_dir()
    root.mkdir(parents=True, exist_ok=True)

    path = root / f"{cid}.json"
    if path.exists():
        payload: Dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
    else:
        payload = {
            "commentator_id": cid,
            "name": commentator_name,
            "title": commentator_title,
            "doc_ids": [],
        }

    payload["name"] = commentator_name
    payload["title"] = commentator_title

    doc_ids = [str(item) for item in payload.get("doc_ids", [])]
    if doc_id not in doc_ids:
        doc_ids.append(doc_id)
    payload["doc_ids"] = sorted(doc_ids)

    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return path
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List


@dataclass(frozen=True)
class _PdfLine:
    text: str
    y0: float
    x0: float


def _median(values: List[float]) -> float:
    if not values:
        return 0.0
    items = sorted(values)
    mid = len(items) // 2
    if len(items) % 2:
        return items[mid]
    return (items[mid - 1] + items[mid]) / 2.0


def _extract_lines_from_page_dict(page_data: Dict) -> List[_PdfLine]:
    lines: List[_PdfLine] = []
    for block in page_data.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            text = "".join(span.get("text", "") for span in spans).strip()
            if not text:
                continue
            bbox = line.get("bbox") or [0.0, 0.0, 0.0, 0.0]
            x0 = float(bbox[0])
            y0 = float(bbox[1])
            lines.append(_PdfLine(text=text, y0=y0, x0=x0))

    lines.sort(key=lambda item: (item.y0, item.x0))
    return lines


def _lines_to_page_text(lines: List[_PdfLine]) -> str:
    if not lines:
        return ""

    y_gaps: List[float] = []
    for idx in range(1, len(lines)):
        gap = lines[idx].y0 - lines[idx - 1].y0
        if gap > 0:
            y_gaps.append(gap)

    median_gap = _median(y_gaps)
    split_threshold = max(14.0, median_gap * 1.45)

    out: List[str] = [lines[0].text]
    for idx in range(1, len(lines)):
        gap = lines[idx].y0 - lines[idx - 1].y0
        if gap >= split_threshold:
            out.append("")
        out.append(lines[idx].text)
    return "\n".join(out)


def extract_pages_text_from_pdf(pdf_path: Path) -> List[str]:
    try:
        import fitz  # type: ignore[import-not-found]
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "PyMuPDF is required for PDF ingestion. Install pymupdf to continue."
        ) from exc

    pages: List[str] = []
    with fitz.open(pdf_path) as doc:
        for page in doc:
            page_data = page.get_text("dict")
            lines = _extract_lines_from_page_dict(page_data)
            text = _lines_to_page_text(lines)
            if not text.strip():
                text = page.get_text("text")
            pages.append(text)
    return pages
```

```bash
grep -n '^def ' app/biblical_muses/commentary/pipeline.py
```

```output
14:def _normalize_line(line: str) -> str:
20:def _prepare_pages_lines(pages: List[str]) -> List[List[str]]:
28:def _extract_footnotes(lines: List[str], page: int) -> Tuple[List[dict], List[str]]:
51:def _paragraphs_from_lines(lines: List[str], page: int, start_index: int) -> List[dict]:
83:def _classify_paragraphs(paragraphs: List[dict], page_count: int) -> List[dict]:
141:def _expand_osis_range(start_osis: str, end_osis: str) -> List[str]:
164:def _write_jsonl(path: Path, rows: Iterable[dict]) -> None:
172:def _write_paragraph_index(paragraphs_jsonl_path: Path, out_path: Path) -> None:
205:def ingest_page_texts(
365:def ingest_pdf(
```

```bash
sed -n '1,210p' app/biblical_muses/commentary/pipeline.py && sed -n '205,383p' app/biblical_muses/commentary/pipeline.py
```

```output
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from biblical_muses.commentary.commentators import commentator_id_from_name
from biblical_muses.commentary.pdf_extract import extract_pages_text_from_pdf
from biblical_muses.commentary.refs import ReferenceMatch, extract_references


def _normalize_line(line: str) -> str:
    text = line.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _prepare_pages_lines(pages: List[str]) -> List[List[str]]:
    prepared: List[List[str]] = []
    for page in pages:
        lines = [_normalize_line(line) for line in page.splitlines()]
        prepared.append(lines)
    return prepared


def _extract_footnotes(lines: List[str], page: int) -> Tuple[List[dict], List[str]]:
    footnotes: List[dict] = []
    kept_lines: List[str] = []

    for line in lines:
        match = re.match(r"^\[(\d+)\]\s*(.+)$", line)
        if not match:
            kept_lines.append(line)
            continue
        label = match.group(1)
        text = match.group(2).strip()
        footnotes.append(
            {
                "footnote_id": "f{}".format(label),
                "page": page,
                "label": label,
                "text": text,
            }
        )

    return footnotes, kept_lines


def _paragraphs_from_lines(lines: List[str], page: int, start_index: int) -> List[dict]:
    paragraphs: List[dict] = []
    buffer: List[str] = []
    idx = start_index

    def flush() -> None:
        nonlocal idx
        if not buffer:
            return
        text = _normalize_line(" ".join(buffer))
        buffer.clear()
        if not text:
            return
        paragraphs.append(
            {
                "paragraph_id": "p{}".format(idx),
                "page_start": page,
                "page_end": page,
                "text": text,
            }
        )
        idx += 1

    for line in lines:
        if not line:
            flush()
            continue
        buffer.append(line)
    flush()
    return paragraphs


def _classify_paragraphs(paragraphs: List[dict], page_count: int) -> List[dict]:
    normalized_counts: Dict[str, int] = {}
    for paragraph in paragraphs:
        normalized = re.sub(r"\s+", " ", paragraph["text"]).strip().lower()
        normalized_counts[normalized] = normalized_counts.get(normalized, 0) + 1

    labels: List[dict] = []
    for paragraph in paragraphs:
        text = paragraph["text"]
        normalized = re.sub(r"\s+", " ", text).strip().lower()
        words = re.findall(r"[A-Za-z0-9']+", text)
        word_count = len(words)
        alpha_chars = [c for c in text if c.isalpha()]
        upper_chars = [c for c in alpha_chars if c.isupper()]
        uppercase_ratio = (
            float(len(upper_chars)) / float(len(alpha_chars)) if alpha_chars else 0.0
        )
        sentence_marks = sum(text.count(mark) for mark in [".", "!", "?", ";", ":"])
        repeat_count = normalized_counts.get(normalized, 0)
        on_edge_page = paragraph["page_start"] in {1, page_count}

        score = 0.0
        if repeat_count >= 2:
            score += 0.35
        if word_count <= 12:
            score += 0.20
        if sentence_marks == 0:
            score += 0.20
        if uppercase_ratio >= 0.65:
            score += 0.20
        if on_edge_page:
            score += 0.10
        if word_count >= 24 and sentence_marks >= 2:
            score -= 0.20

        score = min(1.0, max(0.0, score))
        label = "non_body" if score >= 0.60 else "body"
        confidence = score if label == "non_body" else (1.0 - score)

        labels.append(
            {
                "paragraph_id": paragraph["paragraph_id"],
                "label": label,
                "confidence": round(confidence, 3),
                "score": round(score, 3),
                "signals": {
                    "word_count": word_count,
                    "uppercase_ratio": round(uppercase_ratio, 3),
                    "sentence_marks": sentence_marks,
                    "repeat_count": repeat_count,
                    "edge_page": on_edge_page,
                },
            }
        )

    return labels


def _expand_osis_range(start_osis: str, end_osis: str) -> List[str]:
    try:
        s_book, s_ch, s_vs = start_osis.split(".")
        e_book, e_ch, e_vs = end_osis.split(".")
    except ValueError:
        return [start_osis]

    if s_book != e_book or s_ch != e_ch:
        if start_osis == end_osis:
            return [start_osis]
        return [start_osis, end_osis]

    try:
        start = int(s_vs)
        end = int(e_vs)
    except ValueError:
        return [start_osis]

    if end < start:
        start, end = end, start
    return ["{}.{}.{}".format(s_book, s_ch, verse) for verse in range(start, end + 1)]


def _write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    lines = [json.dumps(row, ensure_ascii=False) for row in rows]
    if lines:
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return
    path.write_text("", encoding="utf-8")


def _write_paragraph_index(paragraphs_jsonl_path: Path, out_path: Path) -> None:
    items: List[dict] = []
    offset = 0
    with paragraphs_jsonl_path.open("rb") as handle:
        for raw_line in handle:
            length = len(raw_line)
            line = raw_line.decode("utf-8").strip()
            if not line:
                offset += length
                continue
            row = json.loads(line)
            paragraph_id = row.get("paragraph_id")
            if paragraph_id:
                items.append(
                    {
                        "paragraph_id": paragraph_id,
                        "offset": offset,
                        "length": length,
                        "page_start": row.get("page_start"),
                        "page_end": row.get("page_end"),
                    }
                )
            offset += length

    out = {
        "file": paragraphs_jsonl_path.name,
        "items": items,
    }
    out_path.write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def ingest_page_texts(
    doc_id: str,
    pages: List[str],
    out_dir: Path,
    filter_non_body: bool = False,
    commentator_name: str | None = None,
def ingest_page_texts(
    doc_id: str,
    pages: List[str],
    out_dir: Path,
    filter_non_body: bool = False,
    commentator_name: str | None = None,
    commentator_title: str = "commentator",
    source_name: str | None = None,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    prepared_pages = _prepare_pages_lines(pages)

    paragraphs: List[dict] = []
    footnotes: List[dict] = []
    paragraph_counter = 1

    pages_debug: List[dict] = []
    for page_idx, page_lines in enumerate(prepared_pages, start=1):
        page_footnotes, non_footnote_lines = _extract_footnotes(page_lines, page_idx)
        footnotes.extend(page_footnotes)

        paras = _paragraphs_from_lines(non_footnote_lines, page_idx, paragraph_counter)
        paragraphs.extend(paras)
        paragraph_counter += len(paras)

        pages_debug.append(
            {
                "page": page_idx,
                "line_count": len(page_lines),
                "cleaned_line_count": len(non_footnote_lines),
            }
        )

    links: List[dict] = []
    labels = _classify_paragraphs(paragraphs, len(prepared_pages))
    labels_by_id = {row["paragraph_id"]: row for row in labels}
    if filter_non_body:
        paragraphs = [
            paragraph
            for paragraph in paragraphs
            if labels_by_id[paragraph["paragraph_id"]]["label"] == "body"
        ]

    footnote_by_label = {f["label"]: f for f in footnotes}
    marker_re = re.compile(r"\[(\d+)\]")
    for paragraph in paragraphs:
        for marker in marker_re.findall(paragraph["text"]):
            footnote = footnote_by_label.get(marker)
            if not footnote:
                continue
            links.append(
                {
                    "paragraph_id": paragraph["paragraph_id"],
                    "footnote_id": footnote["footnote_id"],
                    "marker": marker,
                    "confidence": 1.0,
                }
            )

    references: List[dict] = []

    def append_refs(origin: str, source_id: str, text: str) -> None:
        for ref in extract_references(text):
            ref = ref  # type: ReferenceMatch
            row = {
                "ref_id": "r{}".format(len(references) + 1),
                "origin": origin,
                "raw": ref.raw,
                "start_osis": ref.start_osis,
                "end_osis": ref.end_osis,
                "start_index": ref.start_index,
                "end_index": ref.end_index,
                "confidence": 1.0,
            }
            if origin == "paragraph":
                row["paragraph_id"] = source_id
            else:
                row["footnote_id"] = source_id
            references.append(row)

    for paragraph in paragraphs:
        append_refs("paragraph", paragraph["paragraph_id"], paragraph["text"])
    for footnote in footnotes:
        append_refs("footnote", footnote["footnote_id"], footnote["text"])

    verse_index: Dict[str, List[dict]] = {}
    for ref in references:
        paragraph_id = ref.get("paragraph_id")
        if not paragraph_id:
            continue
        for verse in _expand_osis_range(ref["start_osis"], ref["end_osis"]):
            hits = verse_index.setdefault(verse, [])
            hit = {
                "paragraph_id": paragraph_id,
                "score": 1.0,
                "evidence_ref_ids": [ref["ref_id"]],
            }
            hits.append(hit)

    source = {
        "doc_id": doc_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "page_count": len(pages),
        "filter_non_body": filter_non_body,
    }
    if source_name:
        source["source_name"] = source_name
    if commentator_name:
        source["commentator"] = {
            "id": commentator_id_from_name(commentator_name),
            "name": commentator_name,
            "title": commentator_title,
        }

    (out_dir / "source.json").write_text(
        json.dumps(source, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    _write_jsonl(out_dir / "pages.jsonl", pages_debug)
    _write_jsonl(out_dir / "paragraphs.jsonl", paragraphs)
    _write_jsonl(out_dir / "paragraph_labels.jsonl", labels)
    _write_jsonl(out_dir / "footnotes.jsonl", footnotes)
    _write_jsonl(out_dir / "links_footnotes.jsonl", links)
    _write_jsonl(out_dir / "references.jsonl", references)

    labels_by_id = {row["paragraph_id"]: row for row in labels}
    (out_dir / "paragraph_labels_by_id.json").write_text(
        json.dumps(labels_by_id, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    references_by_paragraph: Dict[str, List[dict]] = {}
    for row in references:
        paragraph_id = row.get("paragraph_id")
        if not paragraph_id:
            continue
        references_by_paragraph.setdefault(str(paragraph_id), []).append(
            {
                "ref_id": row["ref_id"],
                "raw": row["raw"],
                "start_osis": row["start_osis"],
                "end_osis": row["end_osis"],
                "start_index": row["start_index"],
                "end_index": row["end_index"],
                "confidence": row["confidence"],
            }
        )
    (out_dir / "references_by_paragraph.json").write_text(
        json.dumps(references_by_paragraph, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    _write_paragraph_index(
        out_dir / "paragraphs.jsonl", out_dir / "paragraphs.idx.json"
    )

    (out_dir / "verse_index.json").write_text(
        json.dumps(verse_index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def ingest_pdf(
    doc_id: str,
    pdf_path: Path,
    out_dir: Path,
    filter_non_body: bool = False,
    commentator_name: str | None = None,
    commentator_title: str = "commentator",
    source_name: str | None = None,
) -> None:
    pages = extract_pages_text_from_pdf(pdf_path)
    ingest_page_texts(
        doc_id=doc_id,
        pages=pages,
        out_dir=out_dir,
        filter_non_body=filter_non_body,
        commentator_name=commentator_name,
        commentator_title=commentator_title,
        source_name=source_name,
    )
```

```bash
sed -n '1,230p' app/biblical_muses/commentary/source_view.py && sed -n '1,210p' app/biblical_muses/commentary/admin_storage.py && sed -n '1,180p' app/biblical_muses/commentary/ingest_pdf.py
```

```output
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

from biblical_muses.paths import data_dir


def _source_root(doc_id: str) -> Path:
    root = data_dir() / "extractions" / doc_id
    if not root.exists():
        raise FileNotFoundError(doc_id)
    return root


def _read_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _load_doc_state(
    doc_id: str,
) -> Tuple[Path, dict, List[dict], Dict[str, dict], Dict[str, list]]:
    root = _source_root(doc_id)
    source = _read_json(root / "source.json", {})
    idx_payload = _read_json(root / "paragraphs.idx.json", {"items": []})
    items = idx_payload.get("items", [])
    labels = _read_json(root / "paragraph_labels_by_id.json", {})
    refs_by_paragraph = _read_json(root / "references_by_paragraph.json", {})
    return root, source, items, labels, refs_by_paragraph


def _read_paragraph(paragraphs_path: Path, item: dict) -> dict:
    offset = int(item["offset"])
    length = int(item["length"])
    with paragraphs_path.open("rb") as handle:
        handle.seek(offset)
        raw = handle.read(length)
    return json.loads(raw.decode("utf-8").strip())


def _eligible_positions(
    items: List[dict],
    labels_by_id: Dict[str, dict],
    include_non_body: bool,
    required_paragraph_id: str | None = None,
) -> List[int]:
    out: List[int] = []
    for idx, item in enumerate(items):
        paragraph_id = str(item.get("paragraph_id", ""))
        if not paragraph_id:
            continue
        if paragraph_id == required_paragraph_id:
            out.append(idx)
            continue
        if include_non_body:
            out.append(idx)
            continue
        label = labels_by_id.get(paragraph_id, {}).get("label", "body")
        if label == "body":
            out.append(idx)
    return out


def _build_paragraph_rows(
    root: Path,
    selected_positions: List[int],
    items: List[dict],
    labels_by_id: Dict[str, dict],
    refs_by_paragraph: Dict[str, list],
) -> List[dict]:
    paragraphs_path = root / "paragraphs.jsonl"
    rows: List[dict] = []
    for pos in selected_positions:
        item = items[pos]
        paragraph = _read_paragraph(paragraphs_path, item)
        paragraph_id = str(paragraph.get("paragraph_id", ""))
        label_row = labels_by_id.get(paragraph_id, {})
        rows.append(
            {
                **paragraph,
                "label": label_row.get("label", "body"),
                "label_confidence": label_row.get("confidence", 1.0),
                "references": refs_by_paragraph.get(paragraph_id, []),
            }
        )
    return rows


def load_source_window(
    doc_id: str,
    anchor: str,
    before: int = 20,
    after: int = 20,
    include_non_body: bool = False,
) -> dict:
    root, source, items, labels_by_id, refs_by_paragraph = _load_doc_state(doc_id)

    position_by_id = {
        str(item.get("paragraph_id", "")): idx for idx, item in enumerate(items)
    }
    if anchor not in position_by_id:
        raise FileNotFoundError(anchor)
    anchor_pos = position_by_id[anchor]

    eligible = _eligible_positions(
        items, labels_by_id, include_non_body, required_paragraph_id=anchor
    )
    anchor_in_eligible = eligible.index(anchor_pos)

    start = max(0, anchor_in_eligible - max(0, before))
    end = min(len(eligible) - 1, anchor_in_eligible + max(0, after))
    selected_positions = eligible[start : end + 1]

    rows = _build_paragraph_rows(
        root, selected_positions, items, labels_by_id, refs_by_paragraph
    )
    return {
        "doc_id": doc_id,
        "source": source,
        "anchor": anchor,
        "paragraphs": rows,
        "has_prev": start > 0,
        "has_next": end < len(eligible) - 1,
        "prev_anchor": rows[0]["paragraph_id"] if rows else None,
        "next_anchor": rows[-1]["paragraph_id"] if rows else None,
    }


def load_source_before(
    doc_id: str,
    cursor: str,
    limit: int = 20,
    include_non_body: bool = False,
) -> dict:
    root, source, items, labels_by_id, refs_by_paragraph = _load_doc_state(doc_id)
    position_by_id = {
        str(item.get("paragraph_id", "")): idx for idx, item in enumerate(items)
    }
    if cursor not in position_by_id:
        raise FileNotFoundError(cursor)
    cursor_pos = position_by_id[cursor]

    eligible = _eligible_positions(items, labels_by_id, include_non_body)
    before_positions = [pos for pos in eligible if pos < cursor_pos]
    selected_positions = before_positions[-max(0, limit) :]

    rows = _build_paragraph_rows(
        root, selected_positions, items, labels_by_id, refs_by_paragraph
    )
    return {
        "doc_id": doc_id,
        "source": source,
        "cursor": cursor,
        "paragraphs": rows,
        "has_prev": len(before_positions) > len(selected_positions),
    }


def load_source_after(
    doc_id: str,
    cursor: str,
    limit: int = 20,
    include_non_body: bool = False,
) -> dict:
    root, source, items, labels_by_id, refs_by_paragraph = _load_doc_state(doc_id)
    position_by_id = {
        str(item.get("paragraph_id", "")): idx for idx, item in enumerate(items)
    }
    if cursor not in position_by_id:
        raise FileNotFoundError(cursor)
    cursor_pos = position_by_id[cursor]

    eligible = _eligible_positions(items, labels_by_id, include_non_body)
    after_positions = [pos for pos in eligible if pos > cursor_pos]
    selected_positions = after_positions[: max(0, limit)]

    rows = _build_paragraph_rows(
        root, selected_positions, items, labels_by_id, refs_by_paragraph
    )
    return {
        "doc_id": doc_id,
        "source": source,
        "cursor": cursor,
        "paragraphs": rows,
        "has_next": len(after_positions) > len(selected_positions),
    }
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from biblical_muses.paths import data_dir


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> List[dict]:
    if not path.exists():
        return []
    rows: List[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rows.append(json.loads(line))
    return rows


def list_commentators() -> List[dict]:
    root = data_dir() / "commentators"
    if not root.exists():
        return []

    items: List[dict] = []
    for path in sorted(root.glob("*.json")):
        items.append(_read_json(path))
    return sorted(items, key=lambda item: str(item.get("name", "")).lower())


def load_commentator(commentator_id: str) -> dict:
    path = data_dir() / "commentators" / f"{commentator_id}.json"
    return _read_json(path)


def list_extraction_doc_ids() -> List[str]:
    root = data_dir() / "extractions"
    if not root.exists():
        return []
    return sorted([p.name for p in root.iterdir() if p.is_dir()])


def load_extraction_bundle(doc_id: str) -> Dict[str, object]:
    root = data_dir() / "extractions" / doc_id
    if not root.exists():
        raise FileNotFoundError(doc_id)

    source = _read_json(root / "source.json") if (root / "source.json").exists() else {}
    verse_index = (
        _read_json(root / "verse_index.json")
        if (root / "verse_index.json").exists()
        else {}
    )

    return {
        "doc_id": doc_id,
        "source": source,
        "pages": _read_jsonl(root / "pages.jsonl"),
        "paragraphs": _read_jsonl(root / "paragraphs.jsonl"),
        "paragraph_labels": _read_jsonl(root / "paragraph_labels.jsonl"),
        "footnotes": _read_jsonl(root / "footnotes.jsonl"),
        "links_footnotes": _read_jsonl(root / "links_footnotes.jsonl"),
        "references": _read_jsonl(root / "references.jsonl"),
        "verse_index": verse_index,
    }


def list_commentary_for_verse(osis: str) -> List[dict]:
    out: List[dict] = []
    for doc_id in list_extraction_doc_ids():
        root = data_dir() / "extractions" / doc_id
        source_path = root / "source.json"
        index_path = root / "verse_index.json"
        paragraphs_path = root / "paragraphs.jsonl"

        if not (
            source_path.exists() and index_path.exists() and paragraphs_path.exists()
        ):
            continue

        source = _read_json(source_path)
        verse_index = _read_json(index_path)
        hits = verse_index.get(osis, [])
        if not hits:
            continue

        paragraphs = {
            p.get("paragraph_id"): p
            for p in _read_jsonl(paragraphs_path)
            if p.get("paragraph_id")
        }
        commentator = source.get("commentator") or {
            "id": "unknown",
            "name": "Unknown",
            "title": "commentator",
        }
        source_name = str(source.get("source_name") or "Unknown source")

        merged: Dict[str, dict] = {}
        for hit in hits:
            paragraph_id = str(hit.get("paragraph_id", ""))
            if not paragraph_id:
                continue
            paragraph = paragraphs.get(paragraph_id, {})
            text = str(paragraph.get("text", "")).strip()
            if not text:
                continue

            key = f"{doc_id}:{paragraph_id}"
            score = float(hit.get("score", 1.0))
            evidence = [str(item) for item in hit.get("evidence_ref_ids", [])]
            if key not in merged:
                merged[key] = {
                    "doc_id": doc_id,
                    "commentator": commentator,
                    "source_name": source_name,
                    "paragraph_id": paragraph_id,
                    "paragraph_text": text,
                    "score": score,
                    "evidence_ref_ids": evidence,
                }
                continue

            merged[key]["score"] = max(float(merged[key]["score"]), score)
            merged[key]["evidence_ref_ids"] = sorted(
                set(list(merged[key]["evidence_ref_ids"]) + evidence)
            )

        out.extend(merged.values())

    return sorted(
        out,
        key=lambda row: (
            str(row.get("commentator", {}).get("name", "")).lower(),
            -float(row.get("score", 0.0)),
            str(row.get("doc_id", "")),
            str(row.get("paragraph_id", "")),
        ),
    )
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
```

Commentary pipeline end-to-end:
- `pdf_extract.py` converts PDF page geometry into text with blank-line paragraph separation based on vertical gaps.
- `pipeline.py` then transforms page text into structured artifacts:
  1) normalize/split lines,
  2) separate bracket footnotes (`[1] ...`),
  3) build numbered paragraphs (`p1`, `p2`, ...),
  4) classify likely `body` vs `non_body` via heuristic signals,
  5) extract scripture refs from paragraphs/footnotes,
  6) expand verse ranges and build `verse_index.json`.
- It also writes random-access and join indexes:
  - `paragraphs.idx.json` (byte offsets for seek reads),
  - `paragraph_labels_by_id.json`,
  - `references_by_paragraph.json`.
- `source_view.py` consumes those indexes to implement fast "window around anchor" and cursor pagination (`before`/`after`) while optionally filtering non-body blocks.
- `admin_storage.py` provides two query surfaces:
  - bundle inspection (`load_extraction_bundle`),
  - verse lookup across all docs with merged duplicate hits per paragraph (`list_commentary_for_verse`).
- CLI ingestion (`commentary/ingest_pdf.py`) enforces required metadata (`--commentator-name`, `--source-name`) and updates commentator registry files under `data/commentators/`.

```bash
grep -n '^function \|^export default function\|useEffect' web/src/App.tsx
```

```output
1:import React, { useEffect, useMemo, useState } from 'react';
19:function clamp(n: number, min: number, max: number): number {
37:function readUrlState(search: string): UrlState {
59:function buildUrl(state: UrlState): string {
78:function parseOsisStart(osis: string): { book: string; chapter: number; verse: number } | null {
98:function mergeUniqueByParagraphId(current: SourceParagraph[], incoming: SourceParagraph[]): SourceParagraph[] {
104:export default function App(): React.ReactElement {
135:    useEffect(() => {
151:    useEffect(() => {
165:    useEffect(() => {
187:    useEffect(() => {
205:    useEffect(() => {
216:    useEffect(() => {
220:    useEffect(() => {
246:    useEffect(() => {
273:    useEffect(() => {
```

```bash
sed -n '1,200p' web/src/main.tsx && sed -n '1,170p' web/src/api.ts && sed -n '1,220p' web/src/types.ts && sed -n '1,220p' web/src/App.tsx && sed -n '220,460p' web/src/App.tsx && sed -n '460,760p' web/src/App.tsx
```

```output
import React from 'react';
import ReactDOM from 'react-dom/client';

import App from './App';
import './style.css';

const rootEl = document.querySelector<HTMLDivElement>('#root');

if (!rootEl) {
    throw new Error('Missing #root element');
}

ReactDOM.createRoot(rootEl).render(
    <React.StrictMode>
        <App />
    </React.StrictMode>,
);
import type {
    BibleBooksResponse,
    BibleChapterResponse,
    CommentaryVerseResponse,
    SourceAfterResponse,
    SourceBeforeResponse,
    SourceWindowResponse,
} from './types';

const API_BASE = 'http://localhost:8000';

async function apiGet<T>(path: string): Promise<T> {
    const res = await fetch(`${API_BASE}${path}`);

    if (!res.ok) {
        const text = await res.text();
        throw new Error(`API ${res.status}: ${text || res.statusText}`);
    }

    return (await res.json()) as T;
}

export function fetchBibleBooks(): Promise<BibleBooksResponse> {
    return apiGet('/bible/books');
}

export function fetchBibleChapter(book: string, chapter: number): Promise<BibleChapterResponse> {
    return apiGet(`/bible/${encodeURIComponent(book)}/${chapter}`);
}

export function fetchCommentaryForVerse(
    book: string,
    chapter: number,
    verse: number,
): Promise<CommentaryVerseResponse> {
    return apiGet(`/commentary/${encodeURIComponent(book)}/${chapter}/${verse}`);
}

export function fetchSourceParagraphWindow(
    docId: string,
    anchor: string,
    before = 20,
    after = 20,
    includeNonBody = false,
): Promise<SourceWindowResponse> {
    const params = new URLSearchParams({
        anchor,
        before: String(before),
        after: String(after),
        include_non_body: includeNonBody ? 'true' : 'false',
    });
    return apiGet(`/sources/${encodeURIComponent(docId)}/paragraphs/window?${params.toString()}`);
}

export function fetchSourceParagraphsBefore(
    docId: string,
    cursor: string,
    limit = 20,
    includeNonBody = false,
): Promise<SourceBeforeResponse> {
    const params = new URLSearchParams({
        cursor,
        limit: String(limit),
        include_non_body: includeNonBody ? 'true' : 'false',
    });
    return apiGet(`/sources/${encodeURIComponent(docId)}/paragraphs/before?${params.toString()}`);
}

export function fetchSourceParagraphsAfter(
    docId: string,
    cursor: string,
    limit = 20,
    includeNonBody = false,
): Promise<SourceAfterResponse> {
    const params = new URLSearchParams({
        cursor,
        limit: String(limit),
        include_non_body: includeNonBody ? 'true' : 'false',
    });
    return apiGet(`/sources/${encodeURIComponent(docId)}/paragraphs/after?${params.toString()}`);
}
export interface BibleBook {
    osis: string;
    name: string;
    chapters: number;
}

export interface BibleVerse {
    osis: string;
    verse: number;
    text: string;
    paragraph_start: boolean;
}

export interface BibleBooksResponse {
    bible_id: string;
    books: BibleBook[];
}

export interface BibleChapterResponse {
    bible_id: string;
    book: string;
    chapter: number;
    verses: BibleVerse[];
}

export interface CommentaryIdentity {
    id: string;
    name: string;
    title: string;
}

export interface CommentaryResult {
    doc_id: string;
    commentator: CommentaryIdentity;
    source_name: string;
    paragraph_id: string;
    paragraph_text: string;
    score: number;
    evidence_ref_ids: string[];
}

export interface CommentaryVerseResponse {
    osis: string;
    results: CommentaryResult[];
}

export interface SourceReference {
    ref_id: string;
    raw: string;
    start_osis: string;
    end_osis: string;
    start_index: number;
    end_index: number;
    confidence: number;
}

export interface SourceParagraph {
    paragraph_id: string;
    page_start: number;
    page_end: number;
    text: string;
    label: 'body' | 'non_body';
    label_confidence: number;
    references: SourceReference[];
}

export interface SourceWindowResponse {
    doc_id: string;
    source: {
        doc_id?: string;
        source_name?: string;
        commentator?: CommentaryIdentity;
        created_at?: string;
        page_count?: number;
    };
    anchor: string;
    paragraphs: SourceParagraph[];
    has_prev: boolean;
    has_next: boolean;
    prev_anchor: string | null;
    next_anchor: string | null;
}

export interface SourceBeforeResponse {
    doc_id: string;
    source: SourceWindowResponse['source'];
    cursor: string;
    paragraphs: SourceParagraph[];
    has_prev: boolean;
}

export interface SourceAfterResponse {
    doc_id: string;
    source: SourceWindowResponse['source'];
    cursor: string;
    paragraphs: SourceParagraph[];
    has_next: boolean;
}
import React, { useEffect, useMemo, useState } from 'react';

import {
    fetchBibleBooks,
    fetchBibleChapter,
    fetchCommentaryForVerse,
    fetchSourceParagraphsAfter,
    fetchSourceParagraphsBefore,
    fetchSourceParagraphWindow,
} from './api';
import type {
    BibleBook,
    BibleVerse,
    CommentaryResult,
    SourceParagraph,
    SourceReference,
} from './types';

function clamp(n: number, min: number, max: number): number {
    return Math.max(min, Math.min(max, n));
}

const DEFAULT_BOOK = 'John';
const DEFAULT_CHAPTER = 3;

type ViewMode = 'reader' | 'source';

interface UrlState {
    book: string;
    chapter: number;
    verse: number | null;
    view: ViewMode;
    doc: string | null;
    para: string | null;
}

function readUrlState(search: string): UrlState {
    const params = new URLSearchParams(search);
    const book = params.get('book')?.trim() || DEFAULT_BOOK;

    const rawChapter = Number.parseInt(params.get('chapter') || '', 10);
    const chapter = Number.isFinite(rawChapter) && rawChapter >= 1 ? rawChapter : DEFAULT_CHAPTER;

    const rawVerse = Number.parseInt(params.get('verse') || '', 10);
    const verse = Number.isFinite(rawVerse) && rawVerse >= 1 ? rawVerse : null;

    const rawView = params.get('view');
    const view: ViewMode = rawView === 'source' ? 'source' : 'reader';
    const doc = params.get('doc')?.trim() || null;
    const para = params.get('para')?.trim() || null;

    if (view === 'source' && (!doc || !para)) {
        return { book, chapter, verse, view: 'reader', doc: null, para: null };
    }

    return { book, chapter, verse, view, doc, para };
}

function buildUrl(state: UrlState): string {
    const params = new URLSearchParams();
    params.set('book', state.book);
    params.set('chapter', String(state.chapter));

    if (state.verse != null) {
        params.set('verse', String(state.verse));
    }

    if (state.view === 'source' && state.doc && state.para) {
        params.set('view', 'source');
        params.set('doc', state.doc);
        params.set('para', state.para);
    }

    const query = params.toString();
    return `${window.location.pathname}${query ? `?${query}` : ''}${window.location.hash}`;
}

function parseOsisStart(osis: string): { book: string; chapter: number; verse: number } | null {
    const parts = osis.split('.');
    if (parts.length !== 3) return null;

    const book = parts[0] ?? '';
    const chapterPart = parts[1] ?? '';
    const versePart = parts[2] ?? '';
    if (!book) return null;

    const chapter = Number.parseInt(chapterPart, 10);
    const verse = Number.parseInt(versePart, 10);
    if (!Number.isFinite(chapter) || !Number.isFinite(verse) || chapter < 1 || verse < 1) return null;

    return {
        book,
        chapter,
        verse,
    };
}

function mergeUniqueByParagraphId(current: SourceParagraph[], incoming: SourceParagraph[]): SourceParagraph[] {
    const seen = new Set(current.map((row) => row.paragraph_id));
    const toAdd = incoming.filter((row) => !seen.has(row.paragraph_id));
    return [...current, ...toAdd];
}

export default function App(): React.ReactElement {
    const initialUrl = useMemo(() => readUrlState(window.location.search), []);

    const [books, setBooks] = useState<BibleBook[]>([]);
    const [book, setBook] = useState<string>(initialUrl.book);
    const [chapter, setChapter] = useState<number>(initialUrl.chapter);
    const [chapterInput, setChapterInput] = useState<string>(String(initialUrl.chapter));
    const [verses, setVerses] = useState<BibleVerse[]>([]);
    const [loading, setLoading] = useState<boolean>(true);
    const [error, setError] = useState<string | null>(null);

    const [selectedVerse, setSelectedVerse] = useState<number | null>(initialUrl.verse);
    const [commentary, setCommentary] = useState<CommentaryResult[]>([]);
    const [commentaryLoading, setCommentaryLoading] = useState<boolean>(false);
    const [commentaryError, setCommentaryError] = useState<string | null>(null);

    const [view, setView] = useState<ViewMode>(initialUrl.view);
    const [sourceDocId, setSourceDocId] = useState<string | null>(initialUrl.doc);
    const [sourceAnchor, setSourceAnchor] = useState<string | null>(initialUrl.para);
    const [sourceIncludeNonBody, setSourceIncludeNonBody] = useState<boolean>(false);
    const [sourceParagraphs, setSourceParagraphs] = useState<SourceParagraph[]>([]);
    const [sourceMeta, setSourceMeta] = useState<Record<string, unknown>>({});
    const [sourceLoading, setSourceLoading] = useState<boolean>(false);
    const [sourceError, setSourceError] = useState<string | null>(null);
    const [sourceHasPrev, setSourceHasPrev] = useState<boolean>(false);
    const [sourceHasNext, setSourceHasNext] = useState<boolean>(false);
    const [sourcePaging, setSourcePaging] = useState<'before' | 'after' | null>(null);

    const currentBookMeta = useMemo(() => books.find((b) => b.osis === book) ?? null, [books, book]);
    const maxChapter = currentBookMeta?.chapters ?? 1;

    useEffect(() => {
        const onPopState = (): void => {
            const state = readUrlState(window.location.search);
            setBook(state.book);
            setChapter(state.chapter);
            setChapterInput(String(state.chapter));
            setSelectedVerse(state.verse);
            setView(state.view);
            setSourceDocId(state.doc);
            setSourceAnchor(state.para);
        };

        window.addEventListener('popstate', onPopState);
        return () => window.removeEventListener('popstate', onPopState);
    }, []);

    useEffect(() => {
        const nextUrl = buildUrl({
            book,
            chapter,
            verse: selectedVerse,
            view,
            doc: sourceDocId,
            para: sourceAnchor,
        });
        if (`${window.location.pathname}${window.location.search}${window.location.hash}` !== nextUrl) {
            window.history.replaceState(null, '', nextUrl);
        }
    }, [book, chapter, selectedVerse, view, sourceDocId, sourceAnchor]);

    useEffect(() => {
        let cancelled = false;
        setError(null);
        setLoading(true);

        (async () => {
            try {
                const booksRes = await fetchBibleBooks();
                if (cancelled) return;
                setBooks(booksRes.books);
            } catch (e) {
                if (!cancelled) setError(e instanceof Error ? e.message : String(e));
            } finally {
                if (!cancelled) setLoading(false);
            }
        })();

        return () => {
            cancelled = true;
        };
    }, []);

    useEffect(() => {
        if (books.length === 0) return;

        const fallbackBook = books[0]?.osis ?? DEFAULT_BOOK;
        const nextBook = books.some((b) => b.osis === book) ? book : fallbackBook;
        const nextBookMeta = books.find((b) => b.osis === nextBook) ?? null;
        const nextMaxChapter = nextBookMeta?.chapters ?? 1;
        const nextChapter = clamp(chapter, 1, nextMaxChapter);

        if (nextBook !== book) {
            setBook(nextBook);
        }
        if (nextChapter !== chapter) {
            setChapter(nextChapter);
            setChapterInput(String(nextChapter));
        }
    }, [books, book, chapter]);

    useEffect(() => {
        if (!currentBookMeta) return;
        if (chapter < 1) {
            setChapter(1);
            return;
        }
        if (chapter > maxChapter) {
            setChapter(maxChapter);
        }
    }, [chapter, currentBookMeta, maxChapter]);

    useEffect(() => {
        setChapterInput(String(chapter));
    }, [chapter]);

    useEffect(() => {
    useEffect(() => {
        let cancelled = false;
        setError(null);
        setVerses([]);

        (async () => {
            try {
                const chapterRes = await fetchBibleChapter(book, chapter);
                if (cancelled) return;
                setVerses(chapterRes.verses);

                if (selectedVerse != null && !chapterRes.verses.some((v) => v.verse === selectedVerse)) {
                    setSelectedVerse(null);
                }
                setCommentary([]);
                setCommentaryError(null);
            } catch (e) {
                if (!cancelled) setError(e instanceof Error ? e.message : String(e));
            }
        })();

        return () => {
            cancelled = true;
        };
    }, [book, chapter]);

    useEffect(() => {
        if (selectedVerse == null || view !== 'reader') return;

        let cancelled = false;
        setCommentaryLoading(true);
        setCommentaryError(null);
        setCommentary([]);

        (async () => {
            try {
                const response = await fetchCommentaryForVerse(book, chapter, selectedVerse);
                if (cancelled) return;
                setCommentary(response.results);
            } catch (e) {
                if (!cancelled) {
                    setCommentaryError(e instanceof Error ? e.message : String(e));
                }
            } finally {
                if (!cancelled) setCommentaryLoading(false);
            }
        })();

        return () => {
            cancelled = true;
        };
    }, [book, chapter, selectedVerse, view]);

    useEffect(() => {
        if (view !== 'source') return;
        if (!sourceDocId || !sourceAnchor) {
            setSourceError('Missing source document or paragraph anchor.');
            setSourceParagraphs([]);
            return;
        }

        let cancelled = false;
        setSourceLoading(true);
        setSourceError(null);
        setSourceParagraphs([]);

        (async () => {
            try {
                const payload = await fetchSourceParagraphWindow(
                    sourceDocId,
                    sourceAnchor,
                    20,
                    20,
                    sourceIncludeNonBody,
                );
                if (cancelled) return;
                setSourceMeta(payload.source as Record<string, unknown>);
                setSourceParagraphs(payload.paragraphs);
                setSourceHasPrev(payload.has_prev);
                setSourceHasNext(payload.has_next);
            } catch (e) {
                if (!cancelled) {
                    setSourceError(e instanceof Error ? e.message : String(e));
                }
            } finally {
                if (!cancelled) setSourceLoading(false);
            }
        })();

        return () => {
            cancelled = true;
        };
    }, [view, sourceDocId, sourceAnchor, sourceIncludeNonBody]);

    function pushUrlState(next: UrlState): void {
        window.history.pushState(null, '', buildUrl(next));
        setBook(next.book);
        setChapter(next.chapter);
        setChapterInput(String(next.chapter));
        setSelectedVerse(next.verse);
        setView(next.view);
        setSourceDocId(next.doc);
        setSourceAnchor(next.para);
    }

    function applyChapterInput(): void {
        if (!currentBookMeta) return;

        const parsed = Number.parseInt(chapterInput, 10);
        if (Number.isNaN(parsed)) {
            setChapterInput(String(chapter));
            return;
        }

        const nextChapter = clamp(parsed, 1, maxChapter);
        setChapter(nextChapter);
        setChapterInput(String(nextChapter));
    }

    async function loadEarlierParagraphs(): Promise<void> {
        if (!sourceDocId || sourceParagraphs.length === 0 || sourcePaging != null) return;
        const firstParagraph = sourceParagraphs[0];
        if (!firstParagraph) return;
        const cursor = firstParagraph.paragraph_id;
        setSourcePaging('before');
        try {
            const payload = await fetchSourceParagraphsBefore(
                sourceDocId,
                cursor,
                20,
                sourceIncludeNonBody,
            );
            setSourceParagraphs((current) => {
                const merged = mergeUniqueByParagraphId(payload.paragraphs, current);
                return merged;
            });
            setSourceHasPrev(payload.has_prev);
        } catch (e) {
            setSourceError(e instanceof Error ? e.message : String(e));
        } finally {
            setSourcePaging(null);
        }
    }

    async function loadLaterParagraphs(): Promise<void> {
        if (!sourceDocId || sourceParagraphs.length === 0 || sourcePaging != null) return;
        const lastParagraph = sourceParagraphs[sourceParagraphs.length - 1];
        if (!lastParagraph) return;
        const cursor = lastParagraph.paragraph_id;
        setSourcePaging('after');
        try {
            const payload = await fetchSourceParagraphsAfter(
                sourceDocId,
                cursor,
                20,
                sourceIncludeNonBody,
            );
            setSourceParagraphs((current) => mergeUniqueByParagraphId(current, payload.paragraphs));
            setSourceHasNext(payload.has_next);
        } catch (e) {
            setSourceError(e instanceof Error ? e.message : String(e));
        } finally {
            setSourcePaging(null);
        }
    }

    function openSourceViewer(item: CommentaryResult): void {
        const next: UrlState = {
            book,
            chapter,
            verse: selectedVerse,
            view: 'source',
            doc: item.doc_id,
            para: item.paragraph_id,
        };
        pushUrlState(next);
        setSourceIncludeNonBody(false);
    }

    function backToReader(): void {
        pushUrlState({
            book,
            chapter,
            verse: selectedVerse,
            view: 'reader',
            doc: null,
            para: null,
        });
    }

    function onReferenceClick(ref: SourceReference): void {
        const parsed = parseOsisStart(ref.start_osis);
        if (!parsed) return;

        pushUrlState({
            book: parsed.book,
            chapter: parsed.chapter,
            verse: parsed.verse,
            view: 'reader',
            doc: null,
            para: null,
        });
    }

    function renderParagraphText(text: string, refs: SourceReference[]): React.ReactNode {
        if (refs.length === 0) return text;

        const ordered = [...refs].sort((a, b) => a.start_index - b.start_index);
        const chunks: React.ReactNode[] = [];
        let cursor = 0;

        for (const ref of ordered) {
            const start = Math.max(0, ref.start_index);
            const end = Math.min(text.length, ref.end_index);
            if (start >= end || start < cursor) {
                continue;
            }

            if (start > cursor) {
                chunks.push(text.slice(cursor, start));
            }

            const refText = text.slice(start, end);
            chunks.push(
                <button
                    key={`${ref.ref_id}:${start}:${end}`}
                    type="button"
                    className="source-ref"
                    onClick={() => onReferenceClick(ref)}
                    title={`${ref.start_osis} -> ${ref.end_osis}`}
                >
                    {refText}
                </button>,
            );
            cursor = end;
        }

        if (cursor < text.length) {
            chunks.push(text.slice(cursor));
        }
        return chunks;
        return chunks;
    }

    if (view === 'source') {
        const commentator = (sourceMeta.commentator as { name?: string; title?: string } | undefined) ?? {};
        const sourceName = String(sourceMeta.source_name ?? 'Unknown source');

        return (
            <div className="app app--source">
                <header className="topbar">
                    <div className="brand">
                        <div className="brand__title">{sourceName}</div>
                        <div className="brand__subtitle">
                            {commentator.name ? `${commentator.name} (${commentator.title ?? 'commentator'})` : ''}
                        </div>
                    </div>

                    <div className="controls">
                        <label className="field field--inline">
                            <input
                                type="checkbox"
                                checked={sourceIncludeNonBody}
                                onChange={(e) => setSourceIncludeNonBody(e.target.checked)}
                            />
                            <span>Show headers/footers</span>
                        </label>

                        <button type="button" className="back-btn" onClick={backToReader}>
                            Back To Reader
                        </button>
                    </div>
                </header>

                <main className="source-page">
                    {sourceError ? <div className="notice notice--error">{sourceError}</div> : null}
                    {sourceLoading ? <div className="placeholder">Loading source...</div> : null}

                    {!sourceLoading && sourceHasPrev ? (
                        <div className="source-nav">
                            <button
                                type="button"
                                className="source-nav__btn"
                                onClick={() => {
                                    void loadEarlierParagraphs();
                                }}
                                disabled={sourcePaging != null}
                            >
                                {sourcePaging === 'before' ? 'Loading...' : 'Load Earlier'}
                            </button>
                        </div>
                    ) : null}

                    <div className="source-paragraphs">
                        {sourceParagraphs.map((paragraph) => (
                            <article
                                key={paragraph.paragraph_id}
                                className={`source-paragraph ${
                                    paragraph.paragraph_id === sourceAnchor ? 'source-paragraph--anchor' : ''
                                }`}
                            >
                                <div className="source-paragraph__meta">
                                    <span>{paragraph.paragraph_id}</span>
                                    <span>
                                        p. {paragraph.page_start}
                                        {paragraph.page_end !== paragraph.page_start
                                            ? `-${paragraph.page_end}`
                                            : ''}
                                    </span>
                                </div>
                                <p className="source-paragraph__text">
                                    {renderParagraphText(paragraph.text, paragraph.references)}
                                </p>
                            </article>
                        ))}
                    </div>

                    {!sourceLoading && sourceHasNext ? (
                        <div className="source-nav">
                            <button
                                type="button"
                                className="source-nav__btn"
                                onClick={() => {
                                    void loadLaterParagraphs();
                                }}
                                disabled={sourcePaging != null}
                            >
                                {sourcePaging === 'after' ? 'Loading...' : 'Load Later'}
                            </button>
                        </div>
                    ) : null}
                </main>
            </div>
        );
    }

    return (
        <div className="app">
            <header className="topbar">
                <div className="brand">
                    <div className="brand__title">Biblical Muses</div>
                    <div className="brand__subtitle">eng-web-c (OSIS)</div>
                </div>

                <div className="controls">
                    <label className="field">
                        <span>Book</span>
                        <select
                            value={book}
                            onChange={(e) => {
                                setBook(e.target.value);
                                setChapter(1);
                                setChapterInput('1');
                                setSelectedVerse(null);
                            }}
                            disabled={loading || books.length === 0}
                        >
                            {books.map((b) => (
                                <option key={b.osis} value={b.osis}>
                                    {b.name} ({b.osis})
                                </option>
                            ))}
                        </select>
                    </label>

                    <label className="field">
                        <span>Chapter</span>
                        <input
                            type="number"
                            min={1}
                            max={maxChapter}
                            value={chapterInput}
                            onChange={(e) => setChapterInput(e.target.value)}
                            onBlur={applyChapterInput}
                            onKeyDown={(e) => {
                                if (e.key === 'Enter') {
                                    applyChapterInput();
                                }
                            }}
                            disabled={loading || !currentBookMeta}
                        />
                    </label>
                </div>
            </header>

            <main className="layout">
                <section className="panel panel--reader" aria-label="Bible reader">
                    <div className="panel__header">
                        <div className="panel__title">
                            {currentBookMeta?.name ?? book} {chapter}
                        </div>
                        <div className="panel__meta">
                            {selectedVerse != null
                                ? `Selected: ${book}.${chapter}.${selectedVerse}`
                                : 'Click a verse to view commentary'}
                        </div>
                    </div>

                    {error ? <div className="notice notice--error">{error}</div> : null}

                    <div className="verses">
                        {verses.map((v) => {
                            const isSelected = selectedVerse != null && v.verse === selectedVerse;

                            return (
                                <React.Fragment key={v.osis}>
                                    {v.paragraph_start ? (
                                        <>
                                            <br />
                                            <br />
                                        </>
                                    ) : null}
                                    <span
                                        className={`verse ${isSelected ? 'verse--selected' : ''}`}
                                        role="button"
                                        tabIndex={0}
                                        onClick={() => setSelectedVerse(v.verse)}
                                        onKeyDown={(e) => {
                                            if (e.key === 'Enter' || e.key === ' ') {
                                                e.preventDefault();
                                                setSelectedVerse(v.verse);
                                            }
                                        }}
                                        title={v.osis}
                                        aria-pressed={isSelected}
                                    >
                                        <span className="verse__n">{v.verse}</span>
                                        <span className="verse__t">{v.text}</span>
                                    </span>{' '}
                                </React.Fragment>
                            );
                        })}
                    </div>
                </section>

                <section className="panel panel--commentary" aria-label="Commentary">
                    <div className="panel__header">
                        <div className="panel__title">Commentary</div>
                    </div>

                    <div className="placeholder">
                        {selectedVerse == null ? (
                            <div className="placeholder__label">Select a verse to begin.</div>
                        ) : commentaryLoading ? (
                            <div className="placeholder__label">Loading commentary...</div>
                        ) : commentaryError ? (
                            <div className="notice notice--error">{commentaryError}</div>
                        ) : commentary.length === 0 ? (
                            <div className="placeholder__label">No commentary found for this verse.</div>
                        ) : (
                            <div className="commentary-list" role="list">
                                {commentary.map((item) => (
                                    <button
                                        key={`${item.doc_id}:${item.paragraph_id}`}
                                        type="button"
                                        className="commentary-item"
                                        role="listitem"
                                        onClick={() => openSourceViewer(item)}
                                    >
                                        <div className="commentary-item__meta">
                                            <div className="commentary-item__name">
                                                {item.commentator.name}
                                                <span className="commentary-item__title">
                                                    {' '}
                                                    ({item.commentator.title})
                                                </span>
                                            </div>
                                            <div className="commentary-item__source">
                                                Source: {item.source_name}
                                            </div>
                                        </div>
                                        <p className="commentary-item__text">{item.paragraph_text}</p>
                                    </button>
                                ))}
                            </div>
                        )}
                    </div>
                </section>
            </main>
        </div>
    );
}
```

```bash
sed -n '1,220p' web/src/style.css
```

```output
:root {
    color-scheme: light;

    --bg-0: #f6f1e6;
    --bg-1: #efe5d0;
    --ink: #1c1a16;
    --muted: rgba(28, 26, 22, 0.7);
    --card: rgba(255, 255, 255, 0.72);
    --card-strong: rgba(255, 255, 255, 0.9);
    --line: rgba(28, 26, 22, 0.12);
    --accent: #8b2f1a;
    --accent-2: #1b5e5a;

    font-family: "Iowan Old Style", "Palatino Linotype", Palatino, "Book Antiqua", serif;
    line-height: 1.5;
    font-weight: 400;
}

* {
    box-sizing: border-box;
}

body {
    margin: 0;
    min-height: 100vh;
    color: var(--ink);
    background:
        radial-gradient(900px 520px at 18% 0%, rgba(139, 47, 26, 0.12), transparent 60%),
        radial-gradient(700px 520px at 88% 14%, rgba(27, 94, 90, 0.12), transparent 62%),
        linear-gradient(180deg, var(--bg-0), var(--bg-1));
}

.app {
    min-height: 100vh;
    display: grid;
    grid-template-rows: auto 1fr;
}

.topbar {
    position: sticky;
    top: 0;
    z-index: 10;
    padding: 1rem 1rem;
    border-bottom: 1px solid var(--line);
    background: rgba(246, 241, 230, 0.86);
    backdrop-filter: blur(8px);
    display: flex;
    gap: 1rem;
    align-items: center;
    justify-content: space-between;
}

.brand__title {
    font-weight: 700;
    letter-spacing: 0.01em;
}

.brand__subtitle {
    margin-top: 0.15rem;
    font-size: 0.9rem;
    color: var(--muted);
}

.controls {
    display: flex;
    gap: 0.75rem;
    align-items: end;
}

.field {
    display: grid;
    gap: 0.25rem;
    font-size: 0.95rem;
}

.field--inline {
    display: flex;
    align-items: center;
    gap: 0.4rem;
}

.field > span {
    color: var(--muted);
    font-size: 0.85rem;
}

select,
input[type='number'] {
    font: inherit;
    padding: 0.5rem 0.6rem;
    border-radius: 10px;
    border: 1px solid var(--line);
    background: var(--card-strong);
    outline: none;
}

select:focus,
input[type='number']:focus {
    border-color: rgba(139, 47, 26, 0.35);
    box-shadow: 0 0 0 4px rgba(139, 47, 26, 0.12);
}

.layout {
    padding: 1rem;
    max-width: 1200px;
    width: 100%;
    margin: 0 auto;
    display: grid;
    grid-template-columns: 1.35fr 0.9fr;
    gap: 1rem;
}

.panel {
    border: 1px solid var(--line);
    border-radius: 16px;
    background: var(--card);
    box-shadow: 0 18px 40px rgba(23, 18, 10, 0.08);
    overflow: hidden;
}

.panel__header {
    padding: 0.9rem 1rem;
    border-bottom: 1px solid var(--line);
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.82), rgba(255, 255, 255, 0.56));
}

.panel__title {
    font-weight: 700;
}

.panel__meta {
    margin-top: 0.15rem;
    color: var(--muted);
    font-size: 0.9rem;
}

.notice {
    margin: 0.75rem 1rem 0;
    padding: 0.6rem 0.75rem;
    border-radius: 12px;
    border: 1px solid var(--line);
    background: rgba(255, 255, 255, 0.65);
}

.notice--error {
    border-color: rgba(139, 47, 26, 0.28);
    background: rgba(139, 47, 26, 0.08);
}

.verses {
    padding: 0.75rem;
    line-height: 1.75;
    white-space: normal;
}

.verse {
    cursor: pointer;
    text-align: left;
    border: 0;
    background: transparent;
    padding: 0.08rem 0.12rem;
    border-radius: 6px;
    display: inline;
    transition: background 140ms ease, color 140ms ease;
}

.verse:hover {
    background: rgba(139, 47, 26, 0.09);
}

.verse:focus-visible {
    outline: 2px solid rgba(139, 47, 26, 0.35);
    outline-offset: 1px;
}

.verse__n {
    font-variant-numeric: tabular-nums;
    color: rgba(28, 26, 22, 0.55);
    font-weight: 700;
    font-size: 0.8rem;
    vertical-align: super;
    margin-right: 0.2rem;
}

.verse__t {
    color: rgba(28, 26, 22, 0.92);
    white-space: pre-wrap;
}

.verse--selected {
    background: rgba(139, 47, 26, 0.16);
}

.placeholder {
    padding: 1rem;
    color: var(--muted);
}

.placeholder__label {
    font-weight: 700;
    color: rgba(28, 26, 22, 0.75);
}

.placeholder__value {
    margin-top: 0.35rem;
    color: var(--ink);
    padding: 0.55rem 0.65rem;
    background: rgba(255, 255, 255, 0.65);
    border: 1px solid var(--line);
    border-radius: 12px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New",
        monospace;
    font-size: 0.95rem;
}

.commentary-list {
    display: grid;
    gap: 0.75rem;
}

```

Frontend runtime walkthrough:
- `main.tsx` mounts `<App />` under StrictMode and imports the global visual language from `style.css`.
- `api.ts` is a small typed adapter over `fetch`; every endpoint call routes through `apiGet<T>()` so HTTP failures become thrown errors with body text.
- `types.ts` mirrors backend payload shapes, especially the source-view models (`SourceParagraph`, `SourceReference`) used for inline reference links.
- `App.tsx` has two modes in one component:
  - `reader` mode: choose book/chapter, fetch chapter text, select verse, fetch commentary hits.
  - `source` mode: open a paragraph anchor in its original source context and paginate around it.
- URL synchronization is first-class:
  - `readUrlState()` hydrates initial app state from query params,
  - `buildUrl()` serializes current state,
  - `replaceState` keeps URL in sync during normal state changes,
  - `pushState` is used for explicit navigation events (open source/back/read ref link).
- Source mode behavior:
  - loads `window` around anchor,
  - optional `include_non_body` toggle,
  - lazy `before`/`after` pagination,
  - renders reference spans as clickable buttons that jump back into reader mode at `start_osis`.
- CSS reinforces the reading-first UX with parchment-like colors, serif typography, split-pane layout on desktop, and single-column fallback on narrow screens.

```bash
ls app/tests && sed -n '1,220p' app/tests/test_import_eng_web_c.py && sed -n '1,220p' app/tests/test_commentary_pipeline.py && sed -n '1,220p' app/tests/test_commentary_source_view.py && sed -n '1,220p' app/tests/test_commentary_admin_storage.py && sed -n '1,200p' app/tests/test_api_bible.py && sed -n '1,180p' app/tests/test_api_commentary.py && sed -n '1,220p' app/tests/test_api_source_view.py && sed -n '1,220p' app/tests/test_api_admin.py
```

```output
__pycache__
conftest.py
test_api_admin.py
test_api_bible.py
test_api_commentary.py
test_api_source_view.py
test_commentary_admin_storage.py
test_commentary_commentators.py
test_commentary_ingest_pdf_cli.py
test_commentary_pdf_extract.py
test_commentary_pipeline.py
test_commentary_source_view.py
test_import_eng_web_c.py
from __future__ import annotations

import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from biblical_muses.bible import storage
from biblical_muses.bible.import_eng_web_c import (
    _iter_chapter_files,
    _parse_verses_from_chapter_html,
    import_eng_web_c,
)


def _write_zip(zip_path: Path, files: dict[str, str]) -> None:
    with ZipFile(zip_path, "w") as zipf:
        for name, content in files.items():
            zipf.writestr(name, content)


def test_parse_verses_strips_inline_notemarks() -> None:
    html = """
    <html><body>
      <div class="main">
        <div class="p">
          <span class="verse" id="V1">1&nbsp;</span>
          In the beginning
          <a href="#FN1" class="notemark">†<span class="popup">footnote</span></a>
          God created.
        </div>
        <div class="p">
          <span class="verse" id="V2">2&nbsp;</span>
          The earth was formless.
        </div>
      </div>
    </body></html>
    """

    verses = _parse_verses_from_chapter_html(html)

    assert verses == [
        (1, "In the beginning God created.", False),
        (2, "The earth was formless.", True),
    ]


def test_parse_verses_preserves_line_breaks() -> None:
    html = """
    <html><body>
      <div class="main">
        <div class="p">
          <span class="verse" id="V1">1&nbsp;</span>
          Blessed are the poor in spirit,<br/>
          for theirs is the kingdom of heaven.
        </div>
      </div>
    </body></html>
    """

    verses = _parse_verses_from_chapter_html(html)

    assert verses == [
        (
            1,
            "Blessed are the poor in spirit,\nfor theirs is the kingdom of heaven.",
            False,
        ),
    ]


def test_parse_verses_marks_new_paragraph_start() -> None:
    html = """
    <html><body>
      <div class="main">
        <div class="p">
          <span class="verse" id="V1">1&nbsp;</span>
          First paragraph text.
        </div>
        <div class="p">
          <span class="verse" id="V2">2&nbsp;</span>
          Second paragraph starts here.
        </div>
      </div>
    </body></html>
    """

    verses = _parse_verses_from_chapter_html(html)

    assert verses == [
        (1, "First paragraph text.", False),
        (2, "Second paragraph starts here.", True),
    ]


def test_iter_chapter_files_maps_known_paratext_ids(tmp_path: Path) -> None:
    zip_path = tmp_path / "sample.zip"
    _write_zip(
        zip_path,
        {
            "JHN03.htm": "<html></html>",
            "ESG01.htm": "<html></html>",
            "foo/JHN01.htm": "<html></html>",
            "README.txt": "ignored",
            "XYZ01.htm": "unknown id",
        },
    )

    with ZipFile(zip_path) as zipf:
        chapters = list(_iter_chapter_files(zipf))

    assert chapters == [
        ("JHN03.htm", "John", 3),
        ("ESG01.htm", "EsthGr", 1),
    ]


def test_import_writes_books_and_chapter_files(
    tmp_path: Path, monkeypatch, capsys
) -> None:  # type: ignore[no-untyped-def]
    zip_path = tmp_path / "eng-web-c_html.zip"
    out_dir = tmp_path / "bible-out"

    _write_zip(
        zip_path,
        {
            "JHN03.htm": """
                <html><body><div class='main'>
                  <div class='p'>
                    <span class='verse' id='V1'>1&nbsp;</span>
                    John chapter three first verse.
                  </div>
                  <div class='p'>
                    <span class='verse' id='V2'>2&nbsp;</span>
                    John chapter three second verse.
                  </div>
                </div></body></html>
            """,
            "DAG01.htm": """
                <html><body><div class='main'>
                  <div class='p'>
                    <span class='verse' id='V1'>1&nbsp;</span>
                    Daniel Greek opening verse.
                  </div>
                </div></body></html>
            """,
            "XYZ01.htm": "<html></html>",
            "GEN01.htm": "<html><body><div class='main'><div class='p'>No verse marker</div></div></body></html>",
        },
    )

    import_eng_web_c(zip_path, out_dir)

    stdout = capsys.readouterr().out
    assert "Import summary:" in stdout
    assert "unknown_paratext_skipped=1" in stdout
    assert "empty_chapters_skipped=1" in stdout
    assert "Unknown Paratext IDs (sample): XYZ" in stdout

    books = json.loads((out_dir / "books.json").read_text(encoding="utf-8"))
    entries = books["books"]
    assert [e["osis"] for e in entries] == ["DanGr", "John"]
    assert entries[0]["chapters"] == 1
    assert entries[1]["chapters"] == 3

    john_ch3 = json.loads(
        (out_dir / "chapters" / "John" / "3.json").read_text(encoding="utf-8")
    )
    assert john_ch3[0] == {
        "osis": "John.3.1",
        "book": "John",
        "chapter": 3,
        "verse": 1,
        "text": "John chapter three first verse.",
        "paragraph_start": False,
    }
    assert john_ch3[1]["paragraph_start"] is True

    dan_gr_ch1 = json.loads(
        (out_dir / "chapters" / "DanGr" / "1.json").read_text(encoding="utf-8")
    )
    assert dan_gr_ch1[0]["osis"] == "DanGr.1.1"

    monkeypatch.setattr(storage, "bible_dir", lambda _bible_id: out_dir)
    loaded_books = storage.load_books("any")
    loaded_chapter = storage.load_chapter("John", 3, "any")

    assert loaded_books[0].osis == "DanGr"
    assert loaded_chapter[1].osis == "John.3.2"


def test_load_chapter_rejects_invalid_osis_book() -> None:
    with pytest.raises(ValueError, match="Invalid OSIS book"):
        storage.load_chapter("NotABook", 1)
from __future__ import annotations

import json
from pathlib import Path

from biblical_muses.commentary.pipeline import ingest_page_texts
from biblical_muses.commentary.refs import extract_references


def test_extract_references_parses_basic_scripture_citations() -> None:
    text = (
        "Paul refers to himself as the least of the apostles (1 Cor 15:9) and "
        "a prisoner in the Lord (Eph 4:1). "
        "He revealed himself to followers (cf. 1 Cor 15:3-8)."
    )

    refs = extract_references(text)

    assert [(r.start_osis, r.end_osis) for r in refs] == [
        ("1Cor.15.9", "1Cor.15.9"),
        ("Eph.4.1", "Eph.4.1"),
        ("1Cor.15.3", "1Cor.15.8"),
    ]


def test_ingest_page_texts_writes_paragraphs_refs_and_verse_index(
    tmp_path: Path,
) -> None:
    pages = [
        """
        The HOLY SEE
        HOMILY OF POPE LEO XIV

        Dear brothers and sisters,

        Paul refers to himself as the least of the apostles (1 Cor 15:9).
        He is a prisoner in the Lord (Eph 4:1).

        Copyright © Dicastery
        """,
        """
        Another paragraph cites mission (cf. Mk 16:15) and
        the proclamation account (1 Cor 15:3-8).
        """,
    ]

    out_dir = tmp_path / "extractions" / "doc-1"
    ingest_page_texts(doc_id="doc-1", pages=pages, out_dir=out_dir)

    paragraphs_path = out_dir / "paragraphs.jsonl"
    references_path = out_dir / "references.jsonl"
    index_path = out_dir / "verse_index.json"
    source_path = out_dir / "source.json"
    paragraph_idx_path = out_dir / "paragraphs.idx.json"
    labels_by_id_path = out_dir / "paragraph_labels_by_id.json"
    refs_by_paragraph_path = out_dir / "references_by_paragraph.json"

    assert paragraphs_path.exists()
    assert references_path.exists()
    assert index_path.exists()
    assert source_path.exists()
    assert paragraph_idx_path.exists()
    assert labels_by_id_path.exists()
    assert refs_by_paragraph_path.exists()

    paragraphs = [
        json.loads(line)
        for line in paragraphs_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    references = [
        json.loads(line)
        for line in references_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    verse_index = json.loads(index_path.read_text(encoding="utf-8"))
    paragraph_idx = json.loads(paragraph_idx_path.read_text(encoding="utf-8"))
    labels_by_id = json.loads(labels_by_id_path.read_text(encoding="utf-8"))
    refs_by_paragraph = json.loads(refs_by_paragraph_path.read_text(encoding="utf-8"))

    assert len(paragraphs) == 5
    assert any("Copyright" in p["text"] for p in paragraphs)

    assert [(r["start_osis"], r["end_osis"]) for r in references] == [
        ("1Cor.15.9", "1Cor.15.9"),
        ("Eph.4.1", "Eph.4.1"),
        ("Mark.16.15", "Mark.16.15"),
        ("1Cor.15.3", "1Cor.15.8"),
    ]

    assert "1Cor.15.9" in verse_index
    assert "1Cor.15.8" in verse_index
    assert "Mark.16.15" in verse_index
    assert all("start_index" in row and "end_index" in row for row in references)

    assert paragraph_idx["file"] == "paragraphs.jsonl"
    assert len(paragraph_idx["items"]) == len(paragraphs)
    assert paragraph_idx["items"][0]["paragraph_id"] == "p1"

    assert "p1" in labels_by_id
    assert labels_by_id["p1"]["label"] in {"body", "non_body"}

    assert any(refs_by_paragraph.values())
    first_ref_group = next(iter(refs_by_paragraph.values()))
    assert "start_osis" in first_ref_group[0]
    assert "start_index" in first_ref_group[0]


def test_ingest_page_texts_can_optionally_filter_non_body_paragraphs(
    tmp_path: Path,
) -> None:
    pages = [
        """
        THE HOLY SEE

        Main body paragraph with enough sentences. It includes meaningful text.
        It cites (Jn 3:16).

        COPYRIGHT NOTICE
        """
    ]

    out_dir = tmp_path / "extractions" / "doc-filter"
    ingest_page_texts(
        doc_id="doc-filter",
        pages=pages,
        out_dir=out_dir,
        filter_non_body=True,
    )

    paragraphs = [
        json.loads(line)
        for line in (out_dir / "paragraphs.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    labels = [
        json.loads(line)
        for line in (out_dir / "paragraph_labels.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]

    assert len(labels) == 3
    assert len(paragraphs) == 1
    assert "Main body paragraph" in paragraphs[0]["text"]


def test_ingest_page_texts_extracts_bracket_footnotes(tmp_path: Path) -> None:
    pages = [
        """
        Main paragraph cites Christ (Jn 3:16).[1]

        [1] Cf. Jn 3:16-18 and Rom 5:8.
        """
    ]

    out_dir = tmp_path / "extractions" / "doc-2"
    ingest_page_texts(doc_id="doc-2", pages=pages, out_dir=out_dir)

    footnotes_path = out_dir / "footnotes.jsonl"
    links_path = out_dir / "links_footnotes.jsonl"

    footnotes = [
        json.loads(line)
        for line in footnotes_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    links = [
        json.loads(line)
        for line in links_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    assert len(footnotes) == 1
    assert footnotes[0]["label"] == "1"
    assert "Jn 3:16-18" in footnotes[0]["text"]

    assert len(links) == 1
    assert links[0]["marker"] == "1"
    assert links[0]["confidence"] == 1.0


def test_ingest_page_texts_includes_commentator_metadata(tmp_path: Path) -> None:
    pages = ["Main paragraph cites (Jn 3:16)."]

    out_dir = tmp_path / "extractions" / "doc-commentator"
    ingest_page_texts(
        doc_id="doc-commentator",
        pages=pages,
        out_dir=out_dir,
        commentator_name="Origen",
        commentator_title="Church Father",
        source_name="Homilies on John",
    )

    source = json.loads((out_dir / "source.json").read_text(encoding="utf-8"))
    assert source["source_name"] == "Homilies on John"
    assert source["commentator"] == {
        "id": "origen",
        "name": "Origen",
        "title": "Church Father",
    }
from __future__ import annotations

import json
from pathlib import Path

from biblical_muses.commentary.pipeline import ingest_page_texts
from biblical_muses.commentary.source_view import (
    load_source_after,
    load_source_before,
    load_source_window,
)


def test_load_source_window_hides_non_body_by_default(
    monkeypatch, tmp_path: Path
) -> None:  # type: ignore[no-untyped-def]
    pages = [
        """
        THE HOLY SEE

        Main body paragraph with enough sentences and references (Jn 3:16).

        COPYRIGHT NOTICE

        Another body paragraph with enough text and references (Rom 8:28).
        """
    ]
    data_root = tmp_path / "data"
    out_dir = data_root / "extractions" / "doc-window"
    ingest_page_texts(doc_id="doc-window", pages=pages, out_dir=out_dir)
    monkeypatch.setattr(
        "biblical_muses.commentary.source_view.data_dir", lambda: data_root
    )

    payload = load_source_window(
        doc_id="doc-window",
        anchor="p2",
        before=2,
        after=2,
        include_non_body=False,
    )

    ids = [row["paragraph_id"] for row in payload["paragraphs"]]
    assert "p2" in ids
    assert all(row["label"] == "body" for row in payload["paragraphs"])


def test_load_source_before_and_after_paginate(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    pages = [
        """
        One body paragraph with enough text and references (Jn 3:16).

        Two body paragraph with enough text and references (Jn 3:17).

        Three body paragraph with enough text and references (Jn 3:18).

        Four body paragraph with enough text and references (Jn 3:19).
        """
    ]
    data_root = tmp_path / "data"
    out_dir = data_root / "extractions" / "doc-page"
    ingest_page_texts(doc_id="doc-page", pages=pages, out_dir=out_dir)
    monkeypatch.setattr(
        "biblical_muses.commentary.source_view.data_dir", lambda: data_root
    )

    window = load_source_window(
        doc_id="doc-page",
        anchor="p2",
        before=1,
        after=1,
        include_non_body=True,
    )
    assert [p["paragraph_id"] for p in window["paragraphs"]] == ["p1", "p2", "p3"]

    before = load_source_before(doc_id="doc-page", cursor="p1", limit=2)
    assert before["paragraphs"] == []
    assert before["has_prev"] is False

    after = load_source_after(doc_id="doc-page", cursor="p3", limit=2)
    assert [p["paragraph_id"] for p in after["paragraphs"]] == ["p4"]
    assert after["has_next"] is False


def test_source_window_includes_reference_spans(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    pages = ["Main paragraph cites (Jn 3:16-18)."]
    data_root = tmp_path / "data"
    out_dir = data_root / "extractions" / "doc-refs"
    ingest_page_texts(doc_id="doc-refs", pages=pages, out_dir=out_dir)
    monkeypatch.setattr(
        "biblical_muses.commentary.source_view.data_dir", lambda: data_root
    )

    payload = load_source_window(
        doc_id="doc-refs",
        anchor="p1",
        before=0,
        after=0,
        include_non_body=True,
    )
    refs = payload["paragraphs"][0]["references"]
    assert refs[0]["start_osis"] == "John.3.16"
    assert refs[0]["end_osis"] == "John.3.18"
    assert refs[0]["start_index"] < refs[0]["end_index"]

    idx = json.loads((out_dir / "paragraphs.idx.json").read_text(encoding="utf-8"))
    assert idx["items"][0]["offset"] >= 0
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, cast

from biblical_muses.commentary import admin_storage


def test_list_and_load_commentators(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    data_root = tmp_path / "data"
    commentators = data_root / "commentators"
    commentators.mkdir(parents=True)

    (commentators / "origen.json").write_text(
        json.dumps(
            {
                "commentator_id": "origen",
                "name": "Origen",
                "title": "commentator",
                "doc_ids": ["doc-a"],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "biblical_muses.commentary.admin_storage.data_dir", lambda: data_root
    )

    assert admin_storage.list_commentators()[0]["commentator_id"] == "origen"
    assert admin_storage.load_commentator("origen")["name"] == "Origen"


def test_load_extraction_bundle(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    data_root = tmp_path / "data"
    extraction = data_root / "extractions" / "doc-a"
    extraction.mkdir(parents=True)

    (extraction / "source.json").write_text(
        json.dumps({"doc_id": "doc-a", "filter_non_body": False}) + "\n",
        encoding="utf-8",
    )
    (extraction / "paragraphs.jsonl").write_text(
        json.dumps({"paragraph_id": "p1", "text": "Hello"}) + "\n",
        encoding="utf-8",
    )
    (extraction / "verse_index.json").write_text(
        json.dumps({"John.3.16": [{"paragraph_id": "p1"}]}) + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "biblical_muses.commentary.admin_storage.data_dir", lambda: data_root
    )

    assert admin_storage.list_extraction_doc_ids() == ["doc-a"]
    payload = admin_storage.load_extraction_bundle("doc-a")
    source = cast(Dict[str, Any], payload["source"])
    paragraphs = cast(List[Dict[str, Any]], payload["paragraphs"])
    verse_index = cast(Dict[str, Any], payload["verse_index"])

    assert source["doc_id"] == "doc-a"
    assert paragraphs[0]["paragraph_id"] == "p1"
    assert "John.3.16" in verse_index


def test_list_commentary_for_verse(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    data_root = tmp_path / "data"
    extraction = data_root / "extractions" / "doc-a"
    extraction.mkdir(parents=True)

    (extraction / "source.json").write_text(
        json.dumps(
            {
                "doc_id": "doc-a",
                "source_name": "Homily Collection",
                "commentator": {
                    "id": "origen",
                    "name": "Origen",
                    "title": "commentator",
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (extraction / "paragraphs.jsonl").write_text(
        "\n".join(
            [
                json.dumps({"paragraph_id": "p1", "text": "Paragraph one"}),
                json.dumps({"paragraph_id": "p2", "text": "Paragraph two"}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (extraction / "verse_index.json").write_text(
        json.dumps(
            {
                "John.3.16": [
                    {"paragraph_id": "p1", "score": 0.8, "evidence_ref_ids": ["r1"]},
                    {"paragraph_id": "p1", "score": 0.9, "evidence_ref_ids": ["r2"]},
                    {"paragraph_id": "p2", "score": 0.7, "evidence_ref_ids": ["r3"]},
                ]
            }
        )
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "biblical_muses.commentary.admin_storage.data_dir", lambda: data_root
    )

    rows = admin_storage.list_commentary_for_verse("John.3.16")
    assert len(rows) == 2
    assert rows[0]["score"] == 0.9
    assert rows[0]["evidence_ref_ids"] == ["r1", "r2"]
    assert rows[0]["commentator"]["name"] == "Origen"
    assert rows[0]["source_name"] == "Homily Collection"
from __future__ import annotations

from fastapi.testclient import TestClient

from biblical_muses.api.main import app
from biblical_muses.bible.storage import BibleBook, BibleVerse


def test_health_endpoint() -> None:
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_bible_books_endpoint(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def fake_load_books(_bible_id: str = "eng-web-c") -> list[BibleBook]:
        return [
            BibleBook(osis="Gen", name="Genesis", chapters=50),
            BibleBook(osis="EsthGr", name="Esther (Greek)", chapters=6),
        ]

    monkeypatch.setattr("biblical_muses.api.main.load_books", fake_load_books)

    client = TestClient(app)
    response = client.get("/bible/books")

    assert response.status_code == 200
    assert response.json() == {
        "bible_id": "eng-web-c",
        "books": [
            {"osis": "Gen", "name": "Genesis", "chapters": 50},
            {"osis": "EsthGr", "name": "Esther (Greek)", "chapters": 6},
        ],
    }


def test_bible_chapter_endpoint(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def fake_load_chapter(
        book: str, chapter: int, _bible_id: str = "eng-web-c"
    ) -> list[BibleVerse]:
        assert book == "John"
        assert chapter == 3
        return [
            BibleVerse(
                osis="John.3.16",
                book="John",
                chapter=3,
                verse=16,
                text="For God so loved the world...",
                paragraph_start=False,
            ),
            BibleVerse(
                osis="John.3.17",
                book="John",
                chapter=3,
                verse=17,
                text="For God didn't send his Son...",
                paragraph_start=True,
            ),
        ]

    monkeypatch.setattr("biblical_muses.api.main.load_chapter", fake_load_chapter)

    client = TestClient(app)
    response = client.get("/bible/John/3")

    assert response.status_code == 200
    assert response.json() == {
        "bible_id": "eng-web-c",
        "book": "John",
        "chapter": 3,
        "verses": [
            {
                "osis": "John.3.16",
                "verse": 16,
                "text": "For God so loved the world...",
                "paragraph_start": False,
            },
            {
                "osis": "John.3.17",
                "verse": 17,
                "text": "For God didn't send his Son...",
                "paragraph_start": True,
            },
        ],
    }


def test_bible_chapter_endpoint_not_found(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def fake_load_chapter(
        _book: str, _chapter: int, _bible_id: str = "eng-web-c"
    ) -> list[BibleVerse]:
        raise FileNotFoundError("missing chapter")

    monkeypatch.setattr("biblical_muses.api.main.load_chapter", fake_load_chapter)

    client = TestClient(app)
    response = client.get("/bible/John/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Chapter not found"}


def test_bible_chapter_endpoint_invalid_book(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def fake_load_chapter(
        _book: str, _chapter: int, _bible_id: str = "eng-web-c"
    ) -> list[BibleVerse]:
        raise ValueError("Invalid OSIS book: NotABook")

    monkeypatch.setattr("biblical_muses.api.main.load_chapter", fake_load_chapter)

    client = TestClient(app)
    response = client.get("/bible/NotABook/1")

    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid OSIS book: NotABook"}
from __future__ import annotations

from fastapi.testclient import TestClient

from biblical_muses.api.main import app


def test_commentary_for_verse_endpoint(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("biblical_muses.api.main.is_valid_osis_book", lambda _b: True)
    monkeypatch.setattr(
        "biblical_muses.api.main.list_commentary_for_verse",
        lambda osis: (
            [
                {
                    "doc_id": "doc-a",
                    "commentator": {
                        "id": "origen",
                        "name": "Origen",
                        "title": "commentator",
                    },
                    "source_name": "Homily Collection",
                    "paragraph_id": "p1",
                    "paragraph_text": "For God so loved the world...",
                    "score": 1.0,
                    "evidence_ref_ids": ["r1"],
                }
            ]
            if osis == "John.3.16"
            else []
        ),
    )

    client = TestClient(app)
    response = client.get("/commentary/John/3/16")

    assert response.status_code == 200
    payload = response.json()
    assert payload["osis"] == "John.3.16"
    assert payload["results"][0]["commentator"]["name"] == "Origen"
    assert payload["results"][0]["source_name"] == "Homily Collection"


def test_commentary_for_verse_endpoint_invalid_book(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("biblical_muses.api.main.is_valid_osis_book", lambda _b: False)

    client = TestClient(app)
    response = client.get("/commentary/NotABook/1/1")

    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid OSIS book: NotABook"}


def test_commentary_for_verse_endpoint_invalid_numbers(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("biblical_muses.api.main.is_valid_osis_book", lambda _b: True)

    client = TestClient(app)
    response = client.get("/commentary/John/0/0")

    assert response.status_code == 400
    assert response.json() == {"detail": "Chapter and verse must be >= 1"}
from __future__ import annotations

from fastapi.testclient import TestClient

from biblical_muses.api.main import app


def test_source_window_endpoint(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(
        "biblical_muses.api.main.load_source_window",
        lambda doc_id, anchor, before, after, include_non_body: {
            "doc_id": doc_id,
            "anchor": anchor,
            "paragraphs": [{"paragraph_id": "p2"}],
            "has_prev": False,
            "has_next": False,
            "before": before,
            "after": after,
            "include_non_body": include_non_body,
        },
    )

    client = TestClient(app)
    response = client.get("/sources/doc-a/paragraphs/window?anchor=p2&before=3&after=4")

    assert response.status_code == 200
    assert response.json()["doc_id"] == "doc-a"
    assert response.json()["anchor"] == "p2"


def test_source_before_after_endpoints(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(
        "biblical_muses.api.main.load_source_before",
        lambda doc_id, cursor, limit, include_non_body: {
            "doc_id": doc_id,
            "cursor": cursor,
            "paragraphs": [],
            "has_prev": False,
            "include_non_body": include_non_body,
            "limit": limit,
        },
    )
    monkeypatch.setattr(
        "biblical_muses.api.main.load_source_after",
        lambda doc_id, cursor, limit, include_non_body: {
            "doc_id": doc_id,
            "cursor": cursor,
            "paragraphs": [{"paragraph_id": "p9"}],
            "has_next": False,
            "include_non_body": include_non_body,
            "limit": limit,
        },
    )

    client = TestClient(app)

    before = client.get("/sources/doc-a/paragraphs/before?cursor=p2&limit=20")
    assert before.status_code == 200
    assert before.json()["cursor"] == "p2"

    after = client.get("/sources/doc-a/paragraphs/after?cursor=p2&limit=20")
    assert after.status_code == 200
    assert after.json()["paragraphs"][0]["paragraph_id"] == "p9"


def test_source_endpoints_not_found(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def missing(*_args, **_kwargs):  # type: ignore[no-untyped-def]
        raise FileNotFoundError("missing")

    monkeypatch.setattr("biblical_muses.api.main.load_source_window", missing)

    client = TestClient(app)
    response = client.get("/sources/missing/paragraphs/window?anchor=p1")

    assert response.status_code == 404
    assert response.json() == {"detail": "Source not found"}
from __future__ import annotations

from fastapi.testclient import TestClient

from biblical_muses.api.main import app


def test_admin_commentators_endpoint(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(
        "biblical_muses.api.main.list_commentators",
        lambda: [
            {
                "commentator_id": "origen",
                "name": "Origen",
                "title": "commentator",
                "doc_ids": ["doc-a"],
            }
        ],
    )

    client = TestClient(app)
    response = client.get("/admin/commentators")

    assert response.status_code == 200
    assert response.json() == {
        "commentators": [
            {
                "commentator_id": "origen",
                "name": "Origen",
                "title": "commentator",
                "doc_ids": ["doc-a"],
            }
        ]
    }


def test_admin_commentator_endpoint(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(
        "biblical_muses.api.main.load_commentator",
        lambda commentator_id: {
            "commentator_id": commentator_id,
            "name": "Origen",
            "title": "commentator",
            "doc_ids": ["doc-a", "doc-b"],
        },
    )

    client = TestClient(app)
    response = client.get("/admin/commentators/origen")

    assert response.status_code == 200
    assert response.json()["doc_ids"] == ["doc-a", "doc-b"]


def test_admin_commentator_endpoint_not_found(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def fake_load(_commentator_id: str) -> dict:
        raise FileNotFoundError("missing")

    monkeypatch.setattr("biblical_muses.api.main.load_commentator", fake_load)

    client = TestClient(app)
    response = client.get("/admin/commentators/missing")

    assert response.status_code == 404
    assert response.json() == {"detail": "Commentator not found"}


def test_admin_extractions_endpoint(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(
        "biblical_muses.api.main.list_extraction_doc_ids",
        lambda: ["doc-a", "doc-b"],
    )

    client = TestClient(app)
    response = client.get("/admin/extractions")

    assert response.status_code == 200
    assert response.json() == {"doc_ids": ["doc-a", "doc-b"]}


def test_admin_extraction_endpoint(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(
        "biblical_muses.api.main.load_extraction_bundle",
        lambda doc_id: {
            "doc_id": doc_id,
            "source": {"doc_id": doc_id},
            "pages": [],
            "paragraphs": [],
            "paragraph_labels": [],
            "footnotes": [],
            "links_footnotes": [],
            "references": [],
            "verse_index": {},
        },
    )

    client = TestClient(app)
    response = client.get("/admin/extractions/doc-a")

    assert response.status_code == 200
    assert response.json()["doc_id"] == "doc-a"


def test_admin_extraction_endpoint_not_found(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def fake_load(_doc_id: str) -> dict:
        raise FileNotFoundError("missing")

    monkeypatch.setattr("biblical_muses.api.main.load_extraction_bundle", fake_load)

    client = TestClient(app)
    response = client.get("/admin/extractions/missing")

    assert response.status_code == 404
    assert response.json() == {"detail": "Extraction not found"}
```

Test suite as executable specification:
- Import tests verify HTML parsing edge cases (footnote stripping, line breaks, paragraph starts), Paratext->OSIS mapping, and on-disk JSON output shape.
- Pipeline tests verify artifact fan-out (`paragraphs`, `references`, `verse_index`, offset index, labels map, refs-by-paragraph), optional non-body filtering, footnote marker linking, and source metadata embedding.
- Source-view tests verify anchor-window slicing, non-body filtering defaults, cursor pagination semantics, and propagation of per-reference spans.
- Admin storage tests verify commentator discovery, extraction bundle loading, and verse-hit merging/dedup behavior.
- API tests verify endpoint contracts, status code translation, and payload shape for bible/commentary/source/admin routes.

Together these tests define the intended data contracts across the whole stack.

End-to-end runtime trace (typical user journey):
1) Data prep phase (offline): import Bible zip and ingest commentary PDFs into `app/data/*` artifacts.
2) User opens web app: React loads books via `/bible/books`, then chapter via `/bible/{book}/{chapter}`.
3) User clicks verse: React requests `/commentary/{book}/{chapter}/{verse}`.
4) Backend scans extraction docs, reads verse index hits, joins paragraph text/source metadata, and returns ranked commentary cards.
5) User opens a card: React switches to `source` mode and asks `/sources/{doc}/paragraphs/window?...` for contextual paragraph window.
6) User paginates: React calls `before`/`after` source endpoints and merges new paragraphs without duplicates.
7) User clicks an inline scripture reference in source mode: React parses `start_osis` and navigates back to reader mode at that verse.

This closes the loop between corpus ingestion, indexed retrieval, and interactive reading UX.

