from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List

from biblical_muses.paths import commentators_dir


def commentator_id_from_name(name: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", name.strip().lower())
    normalized = normalized.strip("-")
    if not normalized:
        raise ValueError("Commentator name cannot be empty")
    return normalized


def register_commentator_source(
    commentator_name: str,
    commentator_title: str,
    doc_id: str,
    index_dir: Path | None = None,
) -> Path:
    cid = commentator_id_from_name(commentator_name)
    root = index_dir or commentators_dir()
    root.mkdir(parents=True, exist_ok=True)

    path = root / f"{cid}.json"
    if path.exists():
        payload: Dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
    else:
        payload = {
            "commentator_id": cid,
            "name": commentator_name,
            "title": commentator_title,
            "doc_ids": [],
        }

    payload["name"] = commentator_name
    payload["title"] = commentator_title

    doc_ids = [str(item) for item in payload.get("doc_ids", [])]
    if doc_id not in doc_ids:
        doc_ids.append(doc_id)
    payload["doc_ids"] = sorted(doc_ids)

    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return path
