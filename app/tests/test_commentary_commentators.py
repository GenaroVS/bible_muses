from __future__ import annotations

import json
from pathlib import Path

import pytest

from biblical_muses.commentary.commentators import (
    commentator_id_from_name,
    register_commentator_source,
)
from biblical_muses.commentary.ingest_pdf import main as ingest_main


def test_commentator_id_from_name_normalizes() -> None:
    assert commentator_id_from_name("Pope Leo XIV") == "pope-leo-xiv"


def test_commentator_id_from_name_rejects_empty() -> None:
    with pytest.raises(ValueError, match="cannot be empty"):
        commentator_id_from_name("   ")


def test_register_commentator_source_accumulates_doc_ids(tmp_path: Path) -> None:
    index_dir = tmp_path / "commentators"

    register_commentator_source("Origen", "commentator", "doc-a", index_dir=index_dir)
    register_commentator_source("Origen", "commentator", "doc-b", index_dir=index_dir)

    payload = json.loads((index_dir / "origen.json").read_text(encoding="utf-8"))
    assert payload["name"] == "Origen"
    assert payload["title"] == "commentator"
    assert payload["doc_ids"] == ["doc-a", "doc-b"]


def test_ingest_cli_requires_commentator_name(tmp_path: Path) -> None:
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(b"%PDF-1.5\n")

    with pytest.raises(SystemExit):
        ingest_main([str(pdf_path)])


def test_ingest_cli_registers_commentator_sources(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    calls: list[dict] = []

    def fake_ingest_pdf(**kwargs):  # type: ignore[no-untyped-def]
        calls.append(kwargs)

    def fake_commentators_dir() -> Path:
        return tmp_path / "data" / "commentators"

    monkeypatch.setattr(
        "biblical_muses.commentary.ingest_pdf.ingest_pdf", fake_ingest_pdf
    )
    monkeypatch.setattr(
        "biblical_muses.commentary.commentators.commentators_dir", fake_commentators_dir
    )

    pdf_path = tmp_path / "source.pdf"
    pdf_path.write_bytes(b"%PDF-1.5\n")
    out_dir = tmp_path / "out"

    ingest_main(
        [
            str(pdf_path),
            "--doc-id",
            "doc-a",
            "--out-dir",
            str(out_dir),
            "--commentator-name",
            "Origen",
            "--source-name",
            "Homily PDF",
        ]
    )
    ingest_main(
        [
            str(pdf_path),
            "--doc-id",
            "doc-b",
            "--out-dir",
            str(out_dir),
            "--commentator-name",
            "Origen",
            "--source-name",
            "Homily PDF",
        ]
    )

    assert len(calls) == 2
    assert calls[0]["commentator_name"] == "Origen"
    assert calls[0]["commentator_title"] == "commentator"
    assert calls[0]["source_name"] == "Homily PDF"

    payload = json.loads(
        (tmp_path / "data" / "commentators" / "origen.json").read_text(encoding="utf-8")
    )
    assert payload["title"] == "commentator"
    assert payload["doc_ids"] == ["doc-a", "doc-b"]
