
# Biblical Muses Backend (MVP)

This backend imports the public-domain `eng-web-c` Bible (HTML zip from eBible.org) into local JSON files and serves them over FastAPI.

## Setup

From `app/`:

```bash
uv sync
```

## Import Bible (from the local zip)

Place `eng-web-c_html.zip` in `app/`, then run:

```bash
uv run python -m biblical_muses.bible.import_eng_web_c --zip eng-web-c_html.zip --out data/bibles/eng-web-c
```

Outputs:
- `app/data/bibles/eng-web-c/books.json`
- `app/data/bibles/eng-web-c/chapters/{OSISBook}/{Chapter}.json`

## Run API

```bash
uv run uvicorn biblical_muses.api.main:app --reload --port 8000
```

Endpoints:
- `GET /bible/books`
- `GET /bible/{book}/{chapter}`
- `GET /commentary/{book}/{chapter}/{verse}`
- `GET /sources/{doc_id}/paragraphs/window?anchor=p1&before=20&after=20&include_non_body=false`
- `GET /sources/{doc_id}/paragraphs/before?cursor=p1&limit=20&include_non_body=false`
- `GET /sources/{doc_id}/paragraphs/after?cursor=p1&limit=20&include_non_body=false`
- `GET /admin/commentators`
- `GET /admin/commentators/{commentator_id}`
- `GET /admin/extractions`
- `GET /admin/extractions/{doc_id}`

## Ingest Commentary PDF (OCR)

This uses PyMuPDF to read PDF text, then writes commentary extraction artifacts under
`app/data/extractions/{doc_id}/`.

```bash
uv run python -m biblical_muses.commentary.ingest_pdf ../sources/20260125-vespri-unita-cristiani_en.pdf --doc-id vespri-20260125 --commentator-name "Pope Leo XIV" --source-name "Vespers 2026-01-25"
```

Optional heuristic filtering of probable header/footer blocks:

```bash
uv run python -m biblical_muses.commentary.ingest_pdf ../sources/20260125-vespri-unita-cristiani_en.pdf --doc-id vespri-20260125 --commentator-name "Pope Leo XIV" --commentator-title "Holy Father" --source-name "Vespers 2026-01-25" --filter-non-body
```

Artifacts include:
- `source.json`
- `pages.jsonl`
- `paragraphs.jsonl`
- `paragraphs.idx.json`
- `paragraph_labels.jsonl` (body/non_body label + confidence per paragraph)
- `paragraph_labels_by_id.json`
- `footnotes.jsonl`
- `links_footnotes.jsonl`
- `references.jsonl`
- `references_by_paragraph.json`
- `verse_index.json`

Commentator registry is also updated at:
- `app/data/commentators/{commentator_id}.json`

## Tests

```bash
uv run pytest
```
