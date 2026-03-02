from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, cast

from biblical_muses.commentary import admin_storage


def test_list_and_load_commentators(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    data_root = tmp_path / "data"
    commentators = data_root / "commentators"
    commentators.mkdir(parents=True)

    (commentators / "origen.json").write_text(
        json.dumps(
            {
                "commentator_id": "origen",
                "name": "Origen",
                "title": "commentator",
                "doc_ids": ["doc-a"],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "biblical_muses.commentary.admin_storage.data_dir", lambda: data_root
    )

    assert admin_storage.list_commentators()[0]["commentator_id"] == "origen"
    assert admin_storage.load_commentator("origen")["name"] == "Origen"


def test_load_extraction_bundle(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    data_root = tmp_path / "data"
    extraction = data_root / "extractions" / "doc-a"
    extraction.mkdir(parents=True)

    (extraction / "source.json").write_text(
        json.dumps({"doc_id": "doc-a", "filter_non_body": False}) + "\n",
        encoding="utf-8",
    )
    (extraction / "paragraphs.jsonl").write_text(
        json.dumps({"paragraph_id": "p1", "text": "Hello"}) + "\n",
        encoding="utf-8",
    )
    (extraction / "verse_index.json").write_text(
        json.dumps({"John.3.16": [{"paragraph_id": "p1"}]}) + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "biblical_muses.commentary.admin_storage.data_dir", lambda: data_root
    )

    assert admin_storage.list_extraction_doc_ids() == ["doc-a"]
    payload = admin_storage.load_extraction_bundle("doc-a")
    source = cast(Dict[str, Any], payload["source"])
    paragraphs = cast(List[Dict[str, Any]], payload["paragraphs"])
    verse_index = cast(Dict[str, Any], payload["verse_index"])

    assert source["doc_id"] == "doc-a"
    assert paragraphs[0]["paragraph_id"] == "p1"
    assert "John.3.16" in verse_index


def test_list_commentary_for_verse(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    data_root = tmp_path / "data"
    extraction = data_root / "extractions" / "doc-a"
    extraction.mkdir(parents=True)

    (extraction / "source.json").write_text(
        json.dumps(
            {
                "doc_id": "doc-a",
                "source_name": "Homily Collection",
                "commentator": {
                    "id": "origen",
                    "name": "Origen",
                    "title": "commentator",
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (extraction / "paragraphs.jsonl").write_text(
        "\n".join(
            [
                json.dumps({"paragraph_id": "p1", "text": "Paragraph one"}),
                json.dumps({"paragraph_id": "p2", "text": "Paragraph two"}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (extraction / "verse_index.json").write_text(
        json.dumps(
            {
                "John.3.16": [
                    {"paragraph_id": "p1", "score": 0.8, "evidence_ref_ids": ["r1"]},
                    {"paragraph_id": "p1", "score": 0.9, "evidence_ref_ids": ["r2"]},
                    {"paragraph_id": "p2", "score": 0.7, "evidence_ref_ids": ["r3"]},
                ]
            }
        )
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "biblical_muses.commentary.admin_storage.data_dir", lambda: data_root
    )

    rows = admin_storage.list_commentary_for_verse("John.3.16")
    assert len(rows) == 2
    assert rows[0]["score"] == 0.9
    assert rows[0]["evidence_ref_ids"] == ["r1", "r2"]
    assert rows[0]["commentator"]["name"] == "Origen"
    assert rows[0]["source_name"] == "Homily Collection"
