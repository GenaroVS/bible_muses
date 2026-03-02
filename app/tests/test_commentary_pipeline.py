from __future__ import annotations

import json
from pathlib import Path

from biblical_muses.commentary.pipeline import ingest_page_texts
from biblical_muses.commentary.refs import extract_references


def test_extract_references_parses_basic_scripture_citations() -> None:
    text = (
        "Paul refers to himself as the least of the apostles (1 Cor 15:9) and "
        "a prisoner in the Lord (Eph 4:1). "
        "He revealed himself to followers (cf. 1 Cor 15:3-8)."
    )

    refs = extract_references(text)

    assert [(r.start_osis, r.end_osis) for r in refs] == [
        ("1Cor.15.9", "1Cor.15.9"),
        ("Eph.4.1", "Eph.4.1"),
        ("1Cor.15.3", "1Cor.15.8"),
    ]


def test_ingest_page_texts_writes_paragraphs_refs_and_verse_index(
    tmp_path: Path,
) -> None:
    pages = [
        """
        The HOLY SEE
        HOMILY OF POPE LEO XIV

        Dear brothers and sisters,

        Paul refers to himself as the least of the apostles (1 Cor 15:9).
        He is a prisoner in the Lord (Eph 4:1).

        Copyright © Dicastery
        """,
        """
        Another paragraph cites mission (cf. Mk 16:15) and
        the proclamation account (1 Cor 15:3-8).
        """,
    ]

    out_dir = tmp_path / "extractions" / "doc-1"
    ingest_page_texts(doc_id="doc-1", pages=pages, out_dir=out_dir)

    paragraphs_path = out_dir / "paragraphs.jsonl"
    references_path = out_dir / "references.jsonl"
    index_path = out_dir / "verse_index.json"
    source_path = out_dir / "source.json"
    paragraph_idx_path = out_dir / "paragraphs.idx.json"
    labels_by_id_path = out_dir / "paragraph_labels_by_id.json"
    refs_by_paragraph_path = out_dir / "references_by_paragraph.json"

    assert paragraphs_path.exists()
    assert references_path.exists()
    assert index_path.exists()
    assert source_path.exists()
    assert paragraph_idx_path.exists()
    assert labels_by_id_path.exists()
    assert refs_by_paragraph_path.exists()

    paragraphs = [
        json.loads(line)
        for line in paragraphs_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    references = [
        json.loads(line)
        for line in references_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    verse_index = json.loads(index_path.read_text(encoding="utf-8"))
    paragraph_idx = json.loads(paragraph_idx_path.read_text(encoding="utf-8"))
    labels_by_id = json.loads(labels_by_id_path.read_text(encoding="utf-8"))
    refs_by_paragraph = json.loads(refs_by_paragraph_path.read_text(encoding="utf-8"))

    assert len(paragraphs) == 5
    assert any("Copyright" in p["text"] for p in paragraphs)

    assert [(r["start_osis"], r["end_osis"]) for r in references] == [
        ("1Cor.15.9", "1Cor.15.9"),
        ("Eph.4.1", "Eph.4.1"),
        ("Mark.16.15", "Mark.16.15"),
        ("1Cor.15.3", "1Cor.15.8"),
    ]

    assert "1Cor.15.9" in verse_index
    assert "1Cor.15.8" in verse_index
    assert "Mark.16.15" in verse_index
    assert all("start_index" in row and "end_index" in row for row in references)

    assert paragraph_idx["file"] == "paragraphs.jsonl"
    assert len(paragraph_idx["items"]) == len(paragraphs)
    assert paragraph_idx["items"][0]["paragraph_id"] == "p1"

    assert "p1" in labels_by_id
    assert labels_by_id["p1"]["label"] in {"body", "non_body"}

    assert any(refs_by_paragraph.values())
    first_ref_group = next(iter(refs_by_paragraph.values()))
    assert "start_osis" in first_ref_group[0]
    assert "start_index" in first_ref_group[0]


def test_ingest_page_texts_can_optionally_filter_non_body_paragraphs(
    tmp_path: Path,
) -> None:
    pages = [
        """
        THE HOLY SEE

        Main body paragraph with enough sentences. It includes meaningful text.
        It cites (Jn 3:16).

        COPYRIGHT NOTICE
        """
    ]

    out_dir = tmp_path / "extractions" / "doc-filter"
    ingest_page_texts(
        doc_id="doc-filter",
        pages=pages,
        out_dir=out_dir,
        filter_non_body=True,
    )

    paragraphs = [
        json.loads(line)
        for line in (out_dir / "paragraphs.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    labels = [
        json.loads(line)
        for line in (out_dir / "paragraph_labels.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]

    assert len(labels) == 3
    assert len(paragraphs) == 1
    assert "Main body paragraph" in paragraphs[0]["text"]


def test_ingest_page_texts_extracts_bracket_footnotes(tmp_path: Path) -> None:
    pages = [
        """
        Main paragraph cites Christ (Jn 3:16).[1]

        [1] Cf. Jn 3:16-18 and Rom 5:8.
        """
    ]

    out_dir = tmp_path / "extractions" / "doc-2"
    ingest_page_texts(doc_id="doc-2", pages=pages, out_dir=out_dir)

    footnotes_path = out_dir / "footnotes.jsonl"
    links_path = out_dir / "links_footnotes.jsonl"

    footnotes = [
        json.loads(line)
        for line in footnotes_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    links = [
        json.loads(line)
        for line in links_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    assert len(footnotes) == 1
    assert footnotes[0]["label"] == "1"
    assert "Jn 3:16-18" in footnotes[0]["text"]

    assert len(links) == 1
    assert links[0]["marker"] == "1"
    assert links[0]["confidence"] == 1.0


def test_ingest_page_texts_includes_commentator_metadata(tmp_path: Path) -> None:
    pages = ["Main paragraph cites (Jn 3:16)."]

    out_dir = tmp_path / "extractions" / "doc-commentator"
    ingest_page_texts(
        doc_id="doc-commentator",
        pages=pages,
        out_dir=out_dir,
        commentator_name="Origen",
        commentator_title="Church Father",
        source_name="Homilies on John",
    )

    source = json.loads((out_dir / "source.json").read_text(encoding="utf-8"))
    assert source["source_name"] == "Homilies on John"
    assert source["commentator"] == {
        "id": "origen",
        "name": "Origen",
        "title": "Church Father",
    }
