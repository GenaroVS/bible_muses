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
