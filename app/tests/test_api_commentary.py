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
