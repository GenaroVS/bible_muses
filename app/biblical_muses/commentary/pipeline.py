from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from biblical_muses.commentary.commentators import commentator_id_from_name
from biblical_muses.commentary.pdf_extract import extract_pages_text_from_pdf
from biblical_muses.commentary.refs import ReferenceMatch, extract_references


def _normalize_line(line: str) -> str:
    text = line.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _prepare_pages_lines(pages: List[str]) -> List[List[str]]:
    prepared: List[List[str]] = []
    for page in pages:
        lines = [_normalize_line(line) for line in page.splitlines()]
        prepared.append(lines)
    return prepared


def _extract_footnotes(lines: List[str], page: int) -> Tuple[List[dict], List[str]]:
    footnotes: List[dict] = []
    kept_lines: List[str] = []

    for line in lines:
        match = re.match(r"^\[(\d+)\]\s*(.+)$", line)
        if not match:
            kept_lines.append(line)
            continue
        label = match.group(1)
        text = match.group(2).strip()
        footnotes.append(
            {
                "footnote_id": "f{}".format(label),
                "page": page,
                "label": label,
                "text": text,
            }
        )

    return footnotes, kept_lines


def _paragraphs_from_lines(lines: List[str], page: int, start_index: int) -> List[dict]:
    paragraphs: List[dict] = []
    buffer: List[str] = []
    idx = start_index

    def flush() -> None:
        nonlocal idx
        if not buffer:
            return
        text = _normalize_line(" ".join(buffer))
        buffer.clear()
        if not text:
            return
        paragraphs.append(
            {
                "paragraph_id": "p{}".format(idx),
                "page_start": page,
                "page_end": page,
                "text": text,
            }
        )
        idx += 1

    for line in lines:
        if not line:
            flush()
            continue
        buffer.append(line)
    flush()
    return paragraphs


def _classify_paragraphs(paragraphs: List[dict], page_count: int) -> List[dict]:
    normalized_counts: Dict[str, int] = {}
    for paragraph in paragraphs:
        normalized = re.sub(r"\s+", " ", paragraph["text"]).strip().lower()
        normalized_counts[normalized] = normalized_counts.get(normalized, 0) + 1

    labels: List[dict] = []
    for paragraph in paragraphs:
        text = paragraph["text"]
        normalized = re.sub(r"\s+", " ", text).strip().lower()
        words = re.findall(r"[A-Za-z0-9']+", text)
        word_count = len(words)
        alpha_chars = [c for c in text if c.isalpha()]
        upper_chars = [c for c in alpha_chars if c.isupper()]
        uppercase_ratio = (
            float(len(upper_chars)) / float(len(alpha_chars)) if alpha_chars else 0.0
        )
        sentence_marks = sum(text.count(mark) for mark in [".", "!", "?", ";", ":"])
        repeat_count = normalized_counts.get(normalized, 0)
        on_edge_page = paragraph["page_start"] in {1, page_count}

        score = 0.0
        if repeat_count >= 2:
            score += 0.35
        if word_count <= 12:
            score += 0.20
        if sentence_marks == 0:
            score += 0.20
        if uppercase_ratio >= 0.65:
            score += 0.20
        if on_edge_page:
            score += 0.10
        if word_count >= 24 and sentence_marks >= 2:
            score -= 0.20

        score = min(1.0, max(0.0, score))
        label = "non_body" if score >= 0.60 else "body"
        confidence = score if label == "non_body" else (1.0 - score)

        labels.append(
            {
                "paragraph_id": paragraph["paragraph_id"],
                "label": label,
                "confidence": round(confidence, 3),
                "score": round(score, 3),
                "signals": {
                    "word_count": word_count,
                    "uppercase_ratio": round(uppercase_ratio, 3),
                    "sentence_marks": sentence_marks,
                    "repeat_count": repeat_count,
                    "edge_page": on_edge_page,
                },
            }
        )

    return labels


def _expand_osis_range(start_osis: str, end_osis: str) -> List[str]:
    try:
        s_book, s_ch, s_vs = start_osis.split(".")
        e_book, e_ch, e_vs = end_osis.split(".")
    except ValueError:
        return [start_osis]

    if s_book != e_book or s_ch != e_ch:
        if start_osis == end_osis:
            return [start_osis]
        return [start_osis, end_osis]

    try:
        start = int(s_vs)
        end = int(e_vs)
    except ValueError:
        return [start_osis]

    if end < start:
        start, end = end, start
    return ["{}.{}.{}".format(s_book, s_ch, verse) for verse in range(start, end + 1)]


def _write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    lines = [json.dumps(row, ensure_ascii=False) for row in rows]
    if lines:
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return
    path.write_text("", encoding="utf-8")


def _write_paragraph_index(paragraphs_jsonl_path: Path, out_path: Path) -> None:
    items: List[dict] = []
    offset = 0
    with paragraphs_jsonl_path.open("rb") as handle:
        for raw_line in handle:
            length = len(raw_line)
            line = raw_line.decode("utf-8").strip()
            if not line:
                offset += length
                continue
            row = json.loads(line)
            paragraph_id = row.get("paragraph_id")
            if paragraph_id:
                items.append(
                    {
                        "paragraph_id": paragraph_id,
                        "offset": offset,
                        "length": length,
                        "page_start": row.get("page_start"),
                        "page_end": row.get("page_end"),
                    }
                )
            offset += length

    out = {
        "file": paragraphs_jsonl_path.name,
        "items": items,
    }
    out_path.write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def ingest_page_texts(
    doc_id: str,
    pages: List[str],
    out_dir: Path,
    filter_non_body: bool = False,
    commentator_name: str | None = None,
    commentator_title: str = "commentator",
    source_name: str | None = None,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    prepared_pages = _prepare_pages_lines(pages)

    paragraphs: List[dict] = []
    footnotes: List[dict] = []
    paragraph_counter = 1

    pages_debug: List[dict] = []
    for page_idx, page_lines in enumerate(prepared_pages, start=1):
        page_footnotes, non_footnote_lines = _extract_footnotes(page_lines, page_idx)
        footnotes.extend(page_footnotes)

        paras = _paragraphs_from_lines(non_footnote_lines, page_idx, paragraph_counter)
        paragraphs.extend(paras)
        paragraph_counter += len(paras)

        pages_debug.append(
            {
                "page": page_idx,
                "line_count": len(page_lines),
                "cleaned_line_count": len(non_footnote_lines),
            }
        )

    links: List[dict] = []
    labels = _classify_paragraphs(paragraphs, len(prepared_pages))
    labels_by_id = {row["paragraph_id"]: row for row in labels}
    if filter_non_body:
        paragraphs = [
            paragraph
            for paragraph in paragraphs
            if labels_by_id[paragraph["paragraph_id"]]["label"] == "body"
        ]

    footnote_by_label = {f["label"]: f for f in footnotes}
    marker_re = re.compile(r"\[(\d+)\]")
    for paragraph in paragraphs:
        for marker in marker_re.findall(paragraph["text"]):
            footnote = footnote_by_label.get(marker)
            if not footnote:
                continue
            links.append(
                {
                    "paragraph_id": paragraph["paragraph_id"],
                    "footnote_id": footnote["footnote_id"],
                    "marker": marker,
                    "confidence": 1.0,
                }
            )

    references: List[dict] = []

    def append_refs(origin: str, source_id: str, text: str) -> None:
        for ref in extract_references(text):
            ref = ref  # type: ReferenceMatch
            row = {
                "ref_id": "r{}".format(len(references) + 1),
                "origin": origin,
                "raw": ref.raw,
                "start_osis": ref.start_osis,
                "end_osis": ref.end_osis,
                "start_index": ref.start_index,
                "end_index": ref.end_index,
                "confidence": 1.0,
            }
            if origin == "paragraph":
                row["paragraph_id"] = source_id
            else:
                row["footnote_id"] = source_id
            references.append(row)

    for paragraph in paragraphs:
        append_refs("paragraph", paragraph["paragraph_id"], paragraph["text"])
    for footnote in footnotes:
        append_refs("footnote", footnote["footnote_id"], footnote["text"])

    verse_index: Dict[str, List[dict]] = {}
    for ref in references:
        paragraph_id = ref.get("paragraph_id")
        if not paragraph_id:
            continue
        for verse in _expand_osis_range(ref["start_osis"], ref["end_osis"]):
            hits = verse_index.setdefault(verse, [])
            hit = {
                "paragraph_id": paragraph_id,
                "score": 1.0,
                "evidence_ref_ids": [ref["ref_id"]],
            }
            hits.append(hit)

    source = {
        "doc_id": doc_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "page_count": len(pages),
        "filter_non_body": filter_non_body,
    }
    if source_name:
        source["source_name"] = source_name
    if commentator_name:
        source["commentator"] = {
            "id": commentator_id_from_name(commentator_name),
            "name": commentator_name,
            "title": commentator_title,
        }

    (out_dir / "source.json").write_text(
        json.dumps(source, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    _write_jsonl(out_dir / "pages.jsonl", pages_debug)
    _write_jsonl(out_dir / "paragraphs.jsonl", paragraphs)
    _write_jsonl(out_dir / "paragraph_labels.jsonl", labels)
    _write_jsonl(out_dir / "footnotes.jsonl", footnotes)
    _write_jsonl(out_dir / "links_footnotes.jsonl", links)
    _write_jsonl(out_dir / "references.jsonl", references)

    labels_by_id = {row["paragraph_id"]: row for row in labels}
    (out_dir / "paragraph_labels_by_id.json").write_text(
        json.dumps(labels_by_id, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    references_by_paragraph: Dict[str, List[dict]] = {}
    for row in references:
        paragraph_id = row.get("paragraph_id")
        if not paragraph_id:
            continue
        references_by_paragraph.setdefault(str(paragraph_id), []).append(
            {
                "ref_id": row["ref_id"],
                "raw": row["raw"],
                "start_osis": row["start_osis"],
                "end_osis": row["end_osis"],
                "start_index": row["start_index"],
                "end_index": row["end_index"],
                "confidence": row["confidence"],
            }
        )
    (out_dir / "references_by_paragraph.json").write_text(
        json.dumps(references_by_paragraph, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    _write_paragraph_index(
        out_dir / "paragraphs.jsonl", out_dir / "paragraphs.idx.json"
    )

    (out_dir / "verse_index.json").write_text(
        json.dumps(verse_index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def ingest_pdf(
    doc_id: str,
    pdf_path: Path,
    out_dir: Path,
    filter_non_body: bool = False,
    commentator_name: str | None = None,
    commentator_title: str = "commentator",
    source_name: str | None = None,
) -> None:
    pages = extract_pages_text_from_pdf(pdf_path)
    ingest_page_texts(
        doc_id=doc_id,
        pages=pages,
        out_dir=out_dir,
        filter_non_body=filter_non_body,
        commentator_name=commentator_name,
        commentator_title=commentator_title,
        source_name=source_name,
    )
