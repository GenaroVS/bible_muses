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
