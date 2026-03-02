from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List


@dataclass(frozen=True)
class _PdfLine:
    text: str
    y0: float
    x0: float


def _median(values: List[float]) -> float:
    if not values:
        return 0.0
    items = sorted(values)
    mid = len(items) // 2
    if len(items) % 2:
        return items[mid]
    return (items[mid - 1] + items[mid]) / 2.0


def _extract_lines_from_page_dict(page_data: Dict) -> List[_PdfLine]:
    lines: List[_PdfLine] = []
    for block in page_data.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            text = "".join(span.get("text", "") for span in spans).strip()
            if not text:
                continue
            bbox = line.get("bbox") or [0.0, 0.0, 0.0, 0.0]
            x0 = float(bbox[0])
            y0 = float(bbox[1])
            lines.append(_PdfLine(text=text, y0=y0, x0=x0))

    lines.sort(key=lambda item: (item.y0, item.x0))
    return lines


def _lines_to_page_text(lines: List[_PdfLine]) -> str:
    if not lines:
        return ""

    y_gaps: List[float] = []
    for idx in range(1, len(lines)):
        gap = lines[idx].y0 - lines[idx - 1].y0
        if gap > 0:
            y_gaps.append(gap)

    median_gap = _median(y_gaps)
    split_threshold = max(14.0, median_gap * 1.45)

    out: List[str] = [lines[0].text]
    for idx in range(1, len(lines)):
        gap = lines[idx].y0 - lines[idx - 1].y0
        if gap >= split_threshold:
            out.append("")
        out.append(lines[idx].text)
    return "\n".join(out)


def extract_pages_text_from_pdf(pdf_path: Path) -> List[str]:
    try:
        import fitz  # type: ignore[import-not-found]
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "PyMuPDF is required for PDF ingestion. Install pymupdf to continue."
        ) from exc

    pages: List[str] = []
    with fitz.open(pdf_path) as doc:
        for page in doc:
            page_data = page.get_text("dict")
            lines = _extract_lines_from_page_dict(page_data)
            text = _lines_to_page_text(lines)
            if not text.strip():
                text = page.get_text("text")
            pages.append(text)
    return pages
