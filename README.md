# Oscar Medical Guidelines -- PDF Scraper + Criteria Tree Explorer

An end-to-end system that discovers and downloads all medical guideline PDFs from Oscar Health's clinical guidelines page, uses an LLM to structure initial medical necessity criteria into JSON decision trees, and provides a UI to browse and navigate them.

Source page: [Oscar Clinical Guidelines: Medical](https://www.hioscar.com/clinical-guidelines/medical)

---

## Prerequisites

- Python 3.11+
- Node.js 20+
- An OpenAI API key (with access to `gpt-5.2`)

## Setup

```bash
# Clone and enter the repo
cd full-stack-feb

# Set your API key
cp .env.example .env
# Edit .env and set OPENAI_API_KEY to your real key
```

### Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
# API running at http://localhost:8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
# UI running at http://localhost:5173 (proxies /api to backend)
```

## Running the Pipeline

Run each step in order via the API:

```bash
# 1. Discover all PDF links from the source page
curl -X POST http://localhost:8000/api/discover

# 2. Download every discovered PDF
curl -X POST http://localhost:8000/api/download

# 3. Structure at least 10 guidelines with the LLM
curl -X POST "http://localhost:8000/api/structure?count=12"

# 4. Open http://localhost:5173 to browse policies and criteria trees
```

---

## Architecture

```
full-stack-feb/
  .env / .env.example         # OpenAI API key
  instructions.md              # Original assignment spec
  oscar.json                   # Reference example of structured output
  backend/
    main.py                    # FastAPI app, API routes, CORS
    models.py                  # SQLAlchemy models (policies, downloads, structured_policies)
    database.py                # SQLite engine/session setup
    scraper.py                 # PDF discovery + download (retry, rate limiting)
    structurer.py              # LLM pipeline: text extraction -> GPT-5.2 -> validation
    schema.py                  # JSON schema for output validation + OpenAI response format
    requirements.txt           # Python dependencies
    pdfs/                      # Downloaded PDF files
    oscar.db                   # SQLite database (created on first run)
  frontend/
    src/
      App.tsx                  # Router setup
      pages/PolicyList.tsx     # Searchable/filterable policy table
      pages/PolicyDetail.tsx   # Policy info + criteria tree view
      components/CriteriaTree.tsx  # Recursive tree with expand/collapse
    vite.config.ts             # Vite + Tailwind + API proxy config
```

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy |
| Database | SQLite (file-based, zero-config) |
| Scraping | requests, BeautifulSoup4 |
| PDF extraction | pdfplumber |
| LLM | OpenAI GPT-5.2 via Responses API with `json_schema` structured output |
| Validation | jsonschema |
| Frontend | React, TypeScript, Vite, Tailwind CSS, React Router |

## Database Schema

### `policies` -- all discovered PDFs (186 records)

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | auto-increment |
| title | TEXT | extracted from page link text |
| pdf_url | TEXT UNIQUE | idempotency key -- reruns skip existing URLs |
| source_page_url | TEXT | `https://www.hioscar.com/clinical-guidelines/medical` |
| discovered_at | DATETIME | UTC timestamp |

### `downloads` -- download outcomes for every PDF

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | auto-increment |
| policy_id | FK -> policies.id | |
| stored_location | TEXT | relative path, e.g. `pdfs/cg008v11.pdf` |
| downloaded_at | DATETIME | UTC timestamp |
| http_status | INTEGER | |
| error | TEXT (nullable) | failure reason if download failed |

### `structured_policies` -- LLM-structured criteria trees

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | auto-increment |
| policy_id | FK -> policies.id (unique) | one tree per policy |
| extracted_text | TEXT | full PDF text from pdfplumber |
| structured_json | JSON | criteria tree matching `oscar.json` shape |
| structured_at | DATETIME | UTC timestamp |
| llm_metadata | JSON | `{"model": "gpt-5.2", "prompt_version": "v1"}` |
| validation_error | TEXT (nullable) | schema validation failures |

---

## How It Works

### A) PDF Discovery (`scraper.py`)

1. Fetches the source page with a polite User-Agent header.
2. Parses HTML with BeautifulSoup; finds all `<a>` tags with text "PDF" and hioscar.com hrefs.
3. Extracts the guideline title from the sibling `<span>` element preceding each PDF link.
4. Inserts into the `policies` table. Uses `pdf_url` uniqueness constraint so reruns are idempotent -- existing URLs are skipped.

### B) PDF Download (`scraper.py`)

1. For each policy, checks if a successful download already exists (idempotent).
2. Oscar serves guideline pages as HTML with the actual PDF embedded in a Contentful CDN iframe. The downloader first fetches the HTML page, extracts the real PDF URL from the `<iframe>` tag, then downloads the PDF.
3. Retry logic: 3 attempts with exponential backoff (1s, 2s, 4s).
4. Rate limiting: 1-second delay between requests.
5. All outcomes (success or failure with reason) are persisted in the `downloads` table.

### C) Structuring Pipeline (`structurer.py`)

1. Selects unstructured policies that have successful downloads. Prioritizes `CG`-prefixed guidelines (clinical guidelines are more likely to have structured medical necessity criteria).
2. Extracts full text from the PDF using pdfplumber.
3. Sends the text to GPT-5.2 via the OpenAI Responses API with a strict `json_schema` response format that enforces the `oscar.json` structure.
4. Cleans the response (strips null fields from leaf nodes to match the reference format).
5. Validates against a JSON schema using the `jsonschema` library.
6. Stores the extracted text, structured JSON, model metadata, and any validation errors.

### D) Frontend

- **Policy List** (`/`): searchable, filterable table of all 186 discovered policies. Shows structured status as a green badge. Filter between All / Structured / Unstructured.
- **Policy Detail** (`/policy/:id`): displays policy title, links to the PDF and source page, download status, and (if structured) an interactive criteria tree.
- **Criteria Tree**: recursive component with expand/collapse per node. AND operators shown as blue badges, OR as amber. Leaf nodes shown with bullet markers. Hierarchical rule IDs displayed in monospace.

---

## Policies Structured (12)

1. (Commercial) Preferred Physician-Administered Specialty Drugs (CG052, Ver. 34)
2. Anesthesia and Sedation in Endoscopic Procedures (CG041, Ver. 11)
3. Antineoplastic and Immunomodulating Agents - Biologics for Autoimmune and Inflammatory Conditions (CG086, Ver. 9)
4. Contact Lenses and Eyeglasses (CG039, Ver. 11)
5. Erythropoiesis-Stimulating Agent (ESA) (CG084, Ver. 4)
6. Gonadotropin-Releasing Hormone Agonists for Prostate Cancer (CG085, Ver. 3)
7. Manual and Electric Breast Pumps (CG002, Ver. 12)
8. Noninvasive Positive Pressure Ventilation (CG003, Ver. 14)
9. Oxygen Therapy (CG005, Ver. 12)
10. Pressure-Reducing Support Surfaces (CG007, Ver. 12)
11. Skilled Nursing Facility Care (CG042, Ver. 12)
12. Varicose Vein Treatment (CG004, Ver. 14)

All 12 passed JSON schema validation with zero errors.

---

## Initial-only Selection Logic

The system extracts only the **initial** medical necessity criteria from each guideline using a multi-layered approach:

### LLM prompt instruction

The system prompt explicitly directs GPT-5.2:

> *"Extract ONLY the INITIAL medical necessity criteria. If the document contains separate Initial and Continuation sections, use only the Initial section. Do NOT include revision, conversion, repair, or continuation criteria. Do NOT include experimental/investigational procedures, billing codes, or references."*

### Deterministic fallback

When a guideline has no explicit "Initial" vs "Continuation" distinction, the LLM extracts the **first complete set of medical necessity criteria** -- typically found under headers like "Criteria for Medically Necessary Procedures" or "Clinical Indications."

### Policy selection heuristic

The pipeline prioritizes `CG`-prefixed policies (Clinical Guidelines) over `PG`-prefixed ones (Pharmacy Guidelines), since CG documents consistently contain structured medical necessity criteria with clear initial/continuation sections.

### Known failure modes

- **Image-only PDFs**: scanned documents with no extractable text fail with a "text too short" error, recorded in the structuring stats.
- **Ambiguous boundaries**: guidelines with unusual formatting may cause the LLM to misidentify the initial/continuation boundary. The full extracted text is stored, so these can be manually reviewed.
- **No criteria tree**: some pharmacy guidelines (PG prefix) don't contain structured criteria at all; these are deprioritized but would produce a minimal or flat tree if processed.

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/policies` | List all policies with download/structured status |
| GET | `/api/policies/{id}` | Single policy with full structured JSON |
| POST | `/api/discover` | Trigger PDF discovery from source page |
| POST | `/api/download` | Download all undiscovered PDFs |
| POST | `/api/structure?count=N` | Structure N policies (default 10) |

## Current Stats

| Metric | Count |
|---|---|
| Policies discovered | 186 |
| PDFs downloaded | 183 |
| Download failures | 3 (pages not yet published) |
| Policies structured | 12 |
| Validation errors | 0 |
