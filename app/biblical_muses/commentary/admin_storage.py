from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from biblical_muses.paths import data_dir


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> List[dict]:
    if not path.exists():
        return []
    rows: List[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rows.append(json.loads(line))
    return rows


def list_commentators() -> List[dict]:
    root = data_dir() / "commentators"
    if not root.exists():
        return []

    items: List[dict] = []
    for path in sorted(root.glob("*.json")):
        items.append(_read_json(path))
    return sorted(items, key=lambda item: str(item.get("name", "")).lower())


def load_commentator(commentator_id: str) -> dict:
    path = data_dir() / "commentators" / f"{commentator_id}.json"
    return _read_json(path)


def list_extraction_doc_ids() -> List[str]:
    root = data_dir() / "extractions"
    if not root.exists():
        return []
    return sorted([p.name for p in root.iterdir() if p.is_dir()])


def load_extraction_bundle(doc_id: str) -> Dict[str, object]:
    root = data_dir() / "extractions" / doc_id
    if not root.exists():
        raise FileNotFoundError(doc_id)

    source = _read_json(root / "source.json") if (root / "source.json").exists() else {}
    verse_index = (
        _read_json(root / "verse_index.json")
        if (root / "verse_index.json").exists()
        else {}
    )

    return {
        "doc_id": doc_id,
        "source": source,
        "pages": _read_jsonl(root / "pages.jsonl"),
        "paragraphs": _read_jsonl(root / "paragraphs.jsonl"),
        "paragraph_labels": _read_jsonl(root / "paragraph_labels.jsonl"),
        "footnotes": _read_jsonl(root / "footnotes.jsonl"),
        "links_footnotes": _read_jsonl(root / "links_footnotes.jsonl"),
        "references": _read_jsonl(root / "references.jsonl"),
        "verse_index": verse_index,
    }


def list_commentary_for_verse(osis: str) -> List[dict]:
    out: List[dict] = []
    for doc_id in list_extraction_doc_ids():
        root = data_dir() / "extractions" / doc_id
        source_path = root / "source.json"
        index_path = root / "verse_index.json"
        paragraphs_path = root / "paragraphs.jsonl"

        if not (
            source_path.exists() and index_path.exists() and paragraphs_path.exists()
        ):
            continue

        source = _read_json(source_path)
        verse_index = _read_json(index_path)
        hits = verse_index.get(osis, [])
        if not hits:
            continue

        paragraphs = {
            p.get("paragraph_id"): p
            for p in _read_jsonl(paragraphs_path)
            if p.get("paragraph_id")
        }
        commentator = source.get("commentator") or {
            "id": "unknown",
            "name": "Unknown",
            "title": "commentator",
        }
        source_name = str(source.get("source_name") or "Unknown source")

        merged: Dict[str, dict] = {}
        for hit in hits:
            paragraph_id = str(hit.get("paragraph_id", ""))
            if not paragraph_id:
                continue
            paragraph = paragraphs.get(paragraph_id, {})
            text = str(paragraph.get("text", "")).strip()
            if not text:
                continue

            key = f"{doc_id}:{paragraph_id}"
            score = float(hit.get("score", 1.0))
            evidence = [str(item) for item in hit.get("evidence_ref_ids", [])]
            if key not in merged:
                merged[key] = {
                    "doc_id": doc_id,
                    "commentator": commentator,
                    "source_name": source_name,
                    "paragraph_id": paragraph_id,
                    "paragraph_text": text,
                    "score": score,
                    "evidence_ref_ids": evidence,
                }
                continue

            merged[key]["score"] = max(float(merged[key]["score"]), score)
            merged[key]["evidence_ref_ids"] = sorted(
                set(list(merged[key]["evidence_ref_ids"]) + evidence)
            )

        out.extend(merged.values())

    return sorted(
        out,
        key=lambda row: (
            str(row.get("commentator", {}).get("name", "")).lower(),
            -float(row.get("score", 0.0)),
            str(row.get("doc_id", "")),
            str(row.get("paragraph_id", "")),
        ),
    )
