from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from biblical_muses.commentary.pdf_extract import extract_pages_text_from_pdf
from biblical_muses.commentary.pipeline import ingest_pdf


def test_extract_pages_text_from_pdf_uses_pymupdf(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(b"%PDF-1.5\n")

    class FakePage:
        def __init__(self, lines: list[dict], fallback_text: str) -> None:
            self._lines = lines
            self._fallback_text = fallback_text

        def get_text(self, mode: str):
            if mode == "dict":
                return {"blocks": [{"type": 0, "lines": self._lines}]}
            assert mode == "text"
            return self._fallback_text

    class FakeDoc:
        def __init__(self) -> None:
            self._pages = [
                FakePage(
                    [
                        {
                            "bbox": [0.0, 10.0, 10.0, 12.0],
                            "spans": [{"text": "First paragraph line one"}],
                        },
                        {
                            "bbox": [0.0, 20.0, 10.0, 22.0],
                            "spans": [{"text": "First paragraph line two"}],
                        },
                        {
                            "bbox": [0.0, 60.0, 10.0, 62.0],
                            "spans": [{"text": "Second paragraph line"}],
                        },
                    ],
                    fallback_text="fallback page one",
                ),
                FakePage(
                    [
                        {
                            "bbox": [0.0, 10.0, 10.0, 12.0],
                            "spans": [{"text": "Page two"}],
                        }
                    ],
                    fallback_text="fallback page two",
                ),
            ]

        def __iter__(self):
            return iter(self._pages)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_val, exc_tb) -> None:
            return None

    def fake_open(path: Path) -> FakeDoc:
        assert path == pdf_path
        return FakeDoc()

    monkeypatch.setitem(sys.modules, "fitz", SimpleNamespace(open=fake_open))

    pages = extract_pages_text_from_pdf(pdf_path)

    assert pages == [
        "First paragraph line one\nFirst paragraph line two\n\nSecond paragraph line",
        "Page two",
    ]


def test_extract_pages_text_from_pdf_falls_back_to_text_mode(
    monkeypatch, tmp_path: Path
) -> None:  # type: ignore[no-untyped-def]
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(b"%PDF-1.5\n")

    class FakePage:
        def get_text(self, mode: str):
            if mode == "dict":
                return {"blocks": []}
            assert mode == "text"
            return "Fallback text paragraph"

    class FakeDoc:
        def __iter__(self):
            return iter([FakePage()])

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_val, exc_tb) -> None:
            return None

    monkeypatch.setitem(sys.modules, "fitz", SimpleNamespace(open=lambda _p: FakeDoc()))

    pages = extract_pages_text_from_pdf(pdf_path)

    assert pages == ["Fallback text paragraph"]


def test_extract_pages_text_from_pdf_errors_when_pymupdf_missing(
    monkeypatch, tmp_path: Path
) -> None:  # type: ignore[no-untyped-def]
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(b"%PDF-1.5\n")

    monkeypatch.delitem(sys.modules, "fitz", raising=False)

    original_import = __import__

    def fake_import(name, *args, **kwargs):  # type: ignore[no-untyped-def]
        if name == "fitz":
            raise ModuleNotFoundError("No module named 'fitz'")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", fake_import)

    with pytest.raises(RuntimeError, match="PyMuPDF"):
        extract_pages_text_from_pdf(pdf_path)


def test_ingest_pdf_extracts_pages_and_writes_bundle(
    monkeypatch, tmp_path: Path
) -> None:  # type: ignore[no-untyped-def]
    def fake_extract(_pdf_path: Path) -> list[str]:
        return ["A paragraph cites (Jn 3:16)."]

    monkeypatch.setattr(
        "biblical_muses.commentary.pipeline.extract_pages_text_from_pdf", fake_extract
    )

    out_dir = tmp_path / "extractions" / "pdf-doc"
    pdf_path = tmp_path / "doc.pdf"
    pdf_path.write_bytes(b"%PDF-1.5\n")

    ingest_pdf(doc_id="pdf-doc", pdf_path=pdf_path, out_dir=out_dir)

    assert (out_dir / "paragraphs.jsonl").exists()
    assert (out_dir / "references.jsonl").exists()
    assert (out_dir / "verse_index.json").exists()
