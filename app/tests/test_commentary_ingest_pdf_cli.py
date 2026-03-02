from __future__ import annotations

import importlib
from pathlib import Path

import pytest

ingest_cli = importlib.import_module("biblical_muses.commentary.ingest_pdf")
ingest_main = getattr(ingest_cli, "main")


def test_ingest_pdf_cli_requires_source_name(tmp_path: Path) -> None:
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\n")

    with pytest.raises(SystemExit) as exc:
        ingest_main(
            [
                str(pdf_path),
                "--commentator-name",
                "Origen",
            ]
        )

    assert exc.value.code == 2


def test_ingest_pdf_cli_passes_source_name(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\n")

    captured: dict[str, object] = {}

    def fake_ingest_pdf(**kwargs):  # type: ignore[no-untyped-def]
        captured.update(kwargs)

    monkeypatch.setattr(
        "biblical_muses.commentary.ingest_pdf.ingest_pdf", fake_ingest_pdf
    )
    monkeypatch.setattr(
        "biblical_muses.commentary.ingest_pdf.register_commentator_source",
        lambda *_args, **_kwargs: None,
    )

    exit_code = ingest_main(
        [
            str(pdf_path),
            "--commentator-name",
            "Origen",
            "--source-name",
            "Homily Collection",
        ]
    )

    assert exit_code == 0
    assert captured["source_name"] == "Homily Collection"
