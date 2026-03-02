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
