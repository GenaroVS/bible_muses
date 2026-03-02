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
