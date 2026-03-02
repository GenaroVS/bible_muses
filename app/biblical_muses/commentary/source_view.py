from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

from biblical_muses.paths import data_dir


def _source_root(doc_id: str) -> Path:
    root = data_dir() / "extractions" / doc_id
    if not root.exists():
        raise FileNotFoundError(doc_id)
    return root


def _read_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _load_doc_state(
    doc_id: str,
) -> Tuple[Path, dict, List[dict], Dict[str, dict], Dict[str, list]]:
    root = _source_root(doc_id)
    source = _read_json(root / "source.json", {})
    idx_payload = _read_json(root / "paragraphs.idx.json", {"items": []})
    items = idx_payload.get("items", [])
    labels = _read_json(root / "paragraph_labels_by_id.json", {})
    refs_by_paragraph = _read_json(root / "references_by_paragraph.json", {})
    return root, source, items, labels, refs_by_paragraph


def _read_paragraph(paragraphs_path: Path, item: dict) -> dict:
    offset = int(item["offset"])
    length = int(item["length"])
    with paragraphs_path.open("rb") as handle:
        handle.seek(offset)
        raw = handle.read(length)
    return json.loads(raw.decode("utf-8").strip())


def _eligible_positions(
    items: List[dict],
    labels_by_id: Dict[str, dict],
    include_non_body: bool,
    required_paragraph_id: str | None = None,
) -> List[int]:
    out: List[int] = []
    for idx, item in enumerate(items):
        paragraph_id = str(item.get("paragraph_id", ""))
        if not paragraph_id:
            continue
        if paragraph_id == required_paragraph_id:
            out.append(idx)
            continue
        if include_non_body:
            out.append(idx)
            continue
        label = labels_by_id.get(paragraph_id, {}).get("label", "body")
        if label == "body":
            out.append(idx)
    return out


def _build_paragraph_rows(
    root: Path,
    selected_positions: List[int],
    items: List[dict],
    labels_by_id: Dict[str, dict],
    refs_by_paragraph: Dict[str, list],
) -> List[dict]:
    paragraphs_path = root / "paragraphs.jsonl"
    rows: List[dict] = []
    for pos in selected_positions:
        item = items[pos]
        paragraph = _read_paragraph(paragraphs_path, item)
        paragraph_id = str(paragraph.get("paragraph_id", ""))
        label_row = labels_by_id.get(paragraph_id, {})
        rows.append(
            {
                **paragraph,
                "label": label_row.get("label", "body"),
                "label_confidence": label_row.get("confidence", 1.0),
                "references": refs_by_paragraph.get(paragraph_id, []),
            }
        )
    return rows


def load_source_window(
    doc_id: str,
    anchor: str,
    before: int = 20,
    after: int = 20,
    include_non_body: bool = False,
) -> dict:
    root, source, items, labels_by_id, refs_by_paragraph = _load_doc_state(doc_id)

    position_by_id = {
        str(item.get("paragraph_id", "")): idx for idx, item in enumerate(items)
    }
    if anchor not in position_by_id:
        raise FileNotFoundError(anchor)
    anchor_pos = position_by_id[anchor]

    eligible = _eligible_positions(
        items, labels_by_id, include_non_body, required_paragraph_id=anchor
    )
    anchor_in_eligible = eligible.index(anchor_pos)

    start = max(0, anchor_in_eligible - max(0, before))
    end = min(len(eligible) - 1, anchor_in_eligible + max(0, after))
    selected_positions = eligible[start : end + 1]

    rows = _build_paragraph_rows(
        root, selected_positions, items, labels_by_id, refs_by_paragraph
    )
    return {
        "doc_id": doc_id,
        "source": source,
        "anchor": anchor,
        "paragraphs": rows,
        "has_prev": start > 0,
        "has_next": end < len(eligible) - 1,
        "prev_anchor": rows[0]["paragraph_id"] if rows else None,
        "next_anchor": rows[-1]["paragraph_id"] if rows else None,
    }


def load_source_before(
    doc_id: str,
    cursor: str,
    limit: int = 20,
    include_non_body: bool = False,
) -> dict:
    root, source, items, labels_by_id, refs_by_paragraph = _load_doc_state(doc_id)
    position_by_id = {
        str(item.get("paragraph_id", "")): idx for idx, item in enumerate(items)
    }
    if cursor not in position_by_id:
        raise FileNotFoundError(cursor)
    cursor_pos = position_by_id[cursor]

    eligible = _eligible_positions(items, labels_by_id, include_non_body)
    before_positions = [pos for pos in eligible if pos < cursor_pos]
    selected_positions = before_positions[-max(0, limit) :]

    rows = _build_paragraph_rows(
        root, selected_positions, items, labels_by_id, refs_by_paragraph
    )
    return {
        "doc_id": doc_id,
        "source": source,
        "cursor": cursor,
        "paragraphs": rows,
        "has_prev": len(before_positions) > len(selected_positions),
    }


def load_source_after(
    doc_id: str,
    cursor: str,
    limit: int = 20,
    include_non_body: bool = False,
) -> dict:
    root, source, items, labels_by_id, refs_by_paragraph = _load_doc_state(doc_id)
    position_by_id = {
        str(item.get("paragraph_id", "")): idx for idx, item in enumerate(items)
    }
    if cursor not in position_by_id:
        raise FileNotFoundError(cursor)
    cursor_pos = position_by_id[cursor]

    eligible = _eligible_positions(items, labels_by_id, include_non_body)
    after_positions = [pos for pos in eligible if pos > cursor_pos]
    selected_positions = after_positions[: max(0, limit)]

    rows = _build_paragraph_rows(
        root, selected_positions, items, labels_by_id, refs_by_paragraph
    )
    return {
        "doc_id": doc_id,
        "source": source,
        "cursor": cursor,
        "paragraphs": rows,
        "has_next": len(after_positions) > len(selected_positions),
    }
