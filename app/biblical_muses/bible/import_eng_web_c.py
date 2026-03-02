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
