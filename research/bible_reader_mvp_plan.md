# Bible Reader + Catholic Commentary (MVP Plan)

## Goal
Build a Bible reader that lets a user select one or more verses and see Catholic commentary paragraphs that reference or discuss that verse range. Commentary is ingested from uploaded PDFs/text files. MVP stores outputs as JSON/JSONL on disk (no DB yet).

## Repo Structure (Monorepo)
- `web/` React + Vite + TypeScript client
- `app/` Python backend (FastAPI) + ingestion tooling (uv project)
- `research/` planning docs + extraction notes + fixtures
- `sources/` sample PDFs (for local experiments)

## Licensing / Text Source
- NABRE is copyrighted; we will not bundle it.
- MVP Bible text: `eng-web-c` (World English Bible, Catholic Edition; Public Domain).
- Bible text stored locally on disk (not committed). We import from `eng-web-c_html.zip`.

## Canon + Identifiers
- Canon: Catholic set as present in `eng-web-c`, including Greek additions as separate OSIS books:
  - `EsthGr` and `DanGr` are separate books in UI and API.
- Identifiers:
  - Verse ID: `OSISBook.Chapter.Verse` (e.g., `John.3.16`)
  - Range: `StartOSIS-EndOSIS` (e.g., `John.3.16-John.3.18`)
- OSIS book IDs follow CrossWire OSIS abbreviations (Catholic + additions).

## Data Storage (JSON-on-disk MVP)

### Bible data
- `app/data/bibles/eng-web-c/`
  - `books.json` ordered list of available books + chapter counts + display names
  - `chapters/{Book}/{Chapter}.json` list of verses:
    - `{ "osis": "John.3.16", "book": "John", "chapter": 3, "verse": 16, "text": "..." }`

### Commentary extraction "doc bundle"
- `app/data/extractions/{doc_id}/`
  - `source.json` metadata (title/author/etc), ingest config, sha256, timestamps
  - `raw.pdf` or `raw.txt`
  - `pages.jsonl` (optional debug for PDFs): blocks/lines with bbox + page numbers
  - `paragraphs.jsonl`:
    - `{ "paragraph_id": "...", "page_start": 1, "page_end": 1, "text": "...", "origin": "inline" }`
  - `footnotes.jsonl`:
    - `{ "footnote_id": "...", "page": 1, "label": "1", "text": "..." }`
  - `links_footnotes.jsonl`:
    - `{ "paragraph_id": "...", "footnote_id": "...", "marker": "1", "confidence": 0.82 }`
  - `references.jsonl` (Bible references found in paragraphs/footnotes):
    - `{ "ref_id": "...", "origin": "inline|footnote", "paragraph_id": "...", "raw": "Jn 3:16-18", "start_osis": "John.3.16", "end_osis": "John.3.18", "confidence": 0.9 }`
  - `verse_index.json` precomputed lookup:
    - maps verse keys (and/or normalized ranges) to ranked paragraph hits with evidence

## Backend (Python / FastAPI in `app/`)

### Services
- API server: serves Bible text, source upload/ingest, commentary query (CORS for Vite dev server).
- Ingestion library: pure Python functions that produce JSON/JSONL artifacts (callable from API and CLI).

### Core API Endpoints (MVP)
- `GET /bible/books`
- `GET /bible/{book}/{chapter}`
- `POST /sources/upload` (multipart pdf/txt) -> returns `doc_id`
- `POST /sources/{doc_id}/ingest` -> runs ingestion, writes artifacts
- `GET /sources/{doc_id}` -> status + artifact counts/paths
- `GET /commentary?doc_id=...&ref=John.3.16-John.3.18` -> ranked paragraphs + linked footnotes + evidence

### Bible Importer (eng-web-c)
- Input: manually downloaded `app/eng-web-c_html.zip`
- Parser reads chapter HTML pages and extracts verses:
  - HTML structure uses `span.verse#V{n}` and verse text inside paragraph blocks
  - Inline footnote markers are links (`a.notemark`) and should be removed from verse text
- Mapping:
  - eBible chapter file prefixes (e.g., `JHN03.htm`, `ESG01.htm`, `DAG01.htm`) map to OSIS books
  - Keep `EsthGr` and `DanGr` as separate books
- Output: `books.json` + chapter JSON files under `app/data/bibles/eng-web-c/`

### Commentary Ingestion (MVP)

Order of support:
1. `.txt` ingestion:
   - split into paragraphs by blank lines
   - extract Bible refs per paragraph
2. PDF ingestion (assume OCR text layer exists, noisy):
   - extract layout-aware text + bboxes (PyMuPDF)
   - reconstruct reading order (simple column heuristic)
   - paragraph segmentation from lines -> paragraphs
   - footnote detection/linking v1 (bottom-of-page + numeric labels / markers)
   - extract Bible refs from paragraph + footnote text (lexicon + regex + OSIS normalization)

### Bible Reference Extraction
- Paragraph-first extraction (reduces false positives; trivial linking)
- Catholic-aware lexicon:
  - standard + deuterocanon + OCR variants (e.g., `Ecclus` -> `Sir`, `Wis`, `1 Macc`, etc.)
- Output stores:
  - raw substring + normalized OSIS start/end + confidence + origin (inline/footnote)

## Web (React in `web/`)

### MVP Screens
- Reader:
  - book selector from `/bible/books`
  - chapter selector from chapter counts
  - render verses; click start/end to select range (OSIS)
- Commentary panel:
  - call `/commentary` with selected range + chosen `doc_id`
  - render returned paragraphs; expandable footnotes

## Milestones (Thin Slices)
1. Import `eng-web-c_html.zip` -> `books.json` + `chapters/*/*.json`
2. FastAPI: `GET /bible/books` and `GET /bible/{book}/{chapter}`
3. React migration in `web/` + chapter reader UI
4. Commentary ingestion for `.txt` + `/commentary` range query using `verse_index.json`
5. Add PDF ingestion with PyMuPDF + debug artifacts (`pages.jsonl`)
6. Footnote extraction/linking + evidence surfacing in API responses

## Non-goals (for MVP)
- No database (Postgres) yet
- No OCR rendering fallback yet (only leverage OCR text layer if present)
- No admin curation UI yet (we’ll add once extraction quality needs manual correction)

## Next Step Checklist (when implementation starts)
- Ensure `app/eng-web-c_html.zip` is not committed (add to `.gitignore`)
- Add minimal FastAPI app + CORS
- Implement importer CLI + verify `John 3` parses cleanly
- Convert `web/` to React + wire `/bible/*` calls
