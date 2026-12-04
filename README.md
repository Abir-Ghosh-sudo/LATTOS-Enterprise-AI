# LATTOS — Enterprise AI Knowledge Workspace

<p align="center">
  <img src="assets/lattos-hero.svg" alt="LATTOS — Enterprise AI knowledge workspace" width="100%" />
</p>

<p align="center">
  <strong>Grounded answers. Connected knowledge.</strong><br/>
  An AI-powered document intelligence workspace that helps teams search approved knowledge, ask questions in natural language, and inspect the evidence behind answers.
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white"/>
  <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white"/>
  <img alt="LangGraph" src="https://img.shields.io/badge/AI-LangGraph-1C3C3C"/>
  <img alt="License" src="https://img.shields.io/badge/License-MIT-green.svg"/>
</p>

---

## Overview

LATTOS is a single-workspace enterprise RAG application. Users can upload supported knowledge documents, ask questions against indexed content, and review the source passages used to generate an answer.

The application is designed around a simple principle: **if the authorized documents do not contain enough evidence, the assistant should say so instead of inventing an answer.**

## What it does

- **Document ingestion** — accepts PDF, DOCX, TXT, and Markdown files.
- **Semantic retrieval** — extracts text, creates overlapping chunks, generates embeddings, and indexes them in Pinecone.
- **Evidence-grounded chat** — retrieves relevant passages and generates answers with source references.
- **Conversation memory** — keeps a short history of turns to support follow-up questions.
- **Guardrails** — checks incoming questions and validates generated answers.
- **Human review workflow** — routes selected sensitive requests to an approval queue; a recorded approval is a review decision, not automatic execution.
- **Workspace observability** — includes trace hooks and operational/guardrail metrics.
- **Responsive web interface** — chat, document library, approvals, and metrics views.

## Architecture

```mermaid
flowchart LR
    U[User / Browser] --> API[FastAPI application]
    API --> G[Input guardrail]
    G --> R[LangGraph RAG workflow]
    R --> E[Cloudflare Workers AI<br/>BGE-M3 embeddings]
    E --> V[(Pinecone vector index)]
    V --> R
    R --> L[Cloudflare Workers AI<br/>Llama chat model]
    L --> O[Output validation]
    O --> A[Answer + source passages]
    U --> UP[Document upload]
    UP --> B2[(Backblaze B2)]
    B2 --> ING[Document ingestion]
    ING --> P[PDF / DOCX / TXT / MD parser]
    P --> E
    P --> V
    API <--> DB[(PostgreSQL)]
    API --> OBS[RIUS observability]
```

### Request lifecycle

1. A user uploads a supported document through the workspace.
2. The browser uploads the file to object storage using a short-lived presigned URL.
3. The ingestion pipeline downloads, parses, chunks, embeds, and indexes the document.
4. A question passes through input checks and the LangGraph workflow.
5. Relevant passages are retrieved from Pinecone using tenant and access metadata filters.
6. The chat model drafts an answer using the retrieved evidence and recent conversation context.
7. Output checks run before the answer and source references are returned.

## Technology stack

| Layer | Technology |
|---|---|
| Backend API | Python, FastAPI, Uvicorn |
| RAG orchestration | LangGraph |
| Chat inference | Cloudflare Workers AI — configurable model |
| Embeddings | Cloudflare Workers AI — configurable embedding model |
| Vector search | Pinecone |
| Object storage | Backblaze B2 (S3-compatible API) |
| Relational data | PostgreSQL, psycopg |
| Document parsing | pypdf, python-docx |
| Observability | RIUS integration |
| Frontend | HTML, CSS, vanilla JavaScript |

The current configuration defaults to Cloudflare's `@cf/meta/llama-3.3-70b-instruct-fp8-fast` chat model and `@cf/baai/bge-m3` embeddings with a 1024-dimensional vector space. These values can be changed through environment configuration.

## Getting started

### 1. Clone the repository

```bash
git clone https://github.com/Abir-Ghosh-sudo/LATTOS-Enterprise-AI.git
cd LATTOS-Enterprise-AI
```

### 2. Create a virtual environment

**Windows (PowerShell)**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local `.env` file in the project root. Never commit real credentials.

| Variable | Purpose |
|---|---|
| `BACKBLAZE_KEY_ID` | Backblaze B2 application key ID |
| `BACKBLAZE_APPLICATION_KEY` | Backblaze B2 application key |
| `BACKBLAZE_REGION` | B2 S3 region, e.g. `us-east-005` |
| `SUPABASE_S3_ENDPOINT`, `SUPABASE_S3_REGION`, `SUPABASE_S3_ACCESS_KEY_ID`, `SUPABASE_S3_SECRET_ACCESS_KEY` | Legacy S3-compatible settings still declared as required by the current Settings class; provide placeholders/valid values until that config is cleaned up |
| `BACKBLAZE_BUCKET_NAME` | Bucket used for uploaded documents |
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account ID |
| `CLOUDFLARE_API_TOKEN` | Cloudflare Workers AI API token |
| `EMBEDDING_PROVIDER` | Embedding provider (default: `cloudflare`) |
| `EMBEDDING_MODEL` | Embedding model (default: `@cf/baai/bge-m3`) |
| `EMBED_DIM` | Embedding vector dimension (default: `1024`) |
| `CHAT_PROVIDER` | Chat provider (default: `cloudflare`) |
| `CHAT_MODEL` | Chat model (default: `@cf/meta/llama-3.3-70b-instruct-fp8-fast`) |
| `PINECONE_API_KEY` | Pinecone API key |
| `PINECONE_INDEX_NAME` | Pinecone index name (default: `lattos`) |
| `PINECONE_CLOUD` | Pinecone index cloud |
| `PINECONE_REGION` | Pinecone index region |
| `PINECONE_INDEX_HOST` | Pinecone index host |
| `DATABASE_URL` | PostgreSQL connection string |
| `RIUS_API_KEY` | RIUS observability API key |

Additional settings such as `HITL_ENABLED`, `MEMORY_TURNS`, `MIN_RELEVANCE`, and `MAX_UPLOAD_BYTES` are configurable in `app/config.py`. Keep secrets in `.env` or your deployment platform's secret manager.

### 5. Initialize the database

Ensure your PostgreSQL database is reachable, then run:

```bash
python scripts/init_db.py
```

### 6. Start the application

```bash
uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

Health endpoints:

- `GET /health/live` — process liveness.
- `GET /health/ready` — database readiness.

## API surface

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Workspace UI |
| GET | `/health/live` | Liveness check |
| GET | `/health/ready` | Database readiness |
| POST | `/api/documents/uploads` | Create a presigned upload |
| POST | `/api/documents/complete` | Complete upload and trigger ingestion |
| GET | `/api/documents` | List accessible documents |
| POST | `/api/chat` | Ask a knowledge question |
| GET | `/api/conversations/{conversation_id}/messages` | Retrieve conversation messages |
| POST | `/api/feedback` | Submit answer feedback |
| GET | `/api/admin/metrics` | Workspace metrics |
| GET | `/api/admin/guardrails` | Guardrail metrics |
| GET | `/api/approvals` | List approval requests |

Interactive API documentation is available at `/api/docs`.

## Repository layout

```text
.
├── app/
│   ├── cloud.py          # Cloudflare Workers AI client
│   ├── config.py         # Environment-backed settings
│   ├── db.py             # PostgreSQL access and audit helpers
│   ├── graph.py          # LangGraph RAG workflow
│   ├── guardrails.py     # Input/output safety checks
│   ├── main.py           # FastAPI routes and UI entry point
│   ├── memory.py         # Conversation history
│   ├── observability.py  # RIUS tracing integration
│   ├── vector.py         # Pinecone search and indexing
│   ├── static/           # CSS and JavaScript
│   └── templates/        # HTML templates
├── worker/
│   └── ingest.py         # Document parsing and indexing pipeline
├── infra/
│   └── schema.sql        # PostgreSQL schema
├── scripts/
│   └── init_db.py        # Database initialization
├── docs/
│   └── SETUP.md          # Setup notes
├── requirements.txt
└── README.md
```

## Security and deployment notes

- This repository currently describes a **single-workspace demo**; the demo principal is not a substitute for production authentication or identity-provider integration.
- Configure tenant identity, authorization, secrets management, rate limiting, and audit retention before exposing the service to real users.
- Keep `.env`, API tokens, database URLs, and storage keys out of Git.
- Uploaded documents are treated as untrusted input. Review access controls and retention policies for your deployment.
- Scanned PDFs need OCR; the current parser extracts embedded PDF text.
- The approval workflow records a human decision. It does not execute destructive or external actions.

## Roadmap

- [ ] Production identity and tenant onboarding
- [ ] Background ingestion queue and retry controls
- [ ] OCR support for scanned documents
- [ ] Automated integration and end-to-end tests
- [ ] Deployment container and production observability dashboards

## Contributing

Issues and pull requests are welcome. For substantial changes, open an issue first to discuss the proposed design.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).
