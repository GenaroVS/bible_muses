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
