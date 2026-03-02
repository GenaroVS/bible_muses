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
