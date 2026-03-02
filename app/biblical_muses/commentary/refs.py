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
