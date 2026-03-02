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
