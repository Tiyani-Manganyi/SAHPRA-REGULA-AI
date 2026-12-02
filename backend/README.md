# SAHPRA Regulatory Intelligence API

FastAPI backend for the SAHPRA Regulatory Agent frontend. It reads regulatory
source material from **Cloudflare R2**, indexes it into a vector store
(retrieval-augmented generation), and answers questions with evidence-linked
citations using **Google Gemini** (`gemini-2.5-flash`).

## What it does

1. **Read & retrieve from R2** — lists objects in your `sahpra` bucket and
   downloads source archives/documents server-side (credentials never reach the
   browser).
2. **"Train" the agent (index)** — extracts text (PDF, DOCX, TXT, MD, CSV, JSON,
   XML), splits it into overlapping chunks, embeds each chunk, and stores it for
   semantic search. This is how the agent learns your documents.
3. **Answer with Gemini** — retrieves the most relevant chunks for a question
   and has Gemini write a grounded answer that cites file name + page/section.
   If Gemini is unreachable it degrades gracefully to an extractive answer from
   the retrieved excerpts, so the agent never hard-fails.

## API (mounted under `/api`)

| Method | Path | Purpose |
|--------|------|---------|
| GET  | `/api/health` | Service status, index counts, provider info |
| GET  | `/api/documents` | List indexed documents |
| POST | `/api/documents/upload` | Upload + index one document (multipart) |
| POST | `/api/chat` | Ask the agent `{ "message": "..." }` |
| GET  | `/api/r2/objects` | List objects in the R2 bucket |
| POST | `/api/r2/ingest-zip?key=<key>` | Ingest a `.zip` archive from R2 |

Interactive docs: `http://localhost:8000/docs`.

## Quick start

```bash
cp .env.example .env     # then edit with your real credentials
./run.sh                 # creates venv, installs deps, runs on :8000
```

Or with Docker:

```bash
docker compose up --build
```

Point the frontend at it via `VITE_API_URL=http://localhost:8000/api`.

## Embeddings & vector store

- **Embeddings:** Gemini `text-embedding-004` when `GEMINI_API_KEY` is set and
  reachable; otherwise a deterministic local fallback so retrieval still works
  offline. The active provider is shown at `/api/health`.
- **Vector store:** SQLite + NumPy cosine search — zero external infrastructure.
  The interface maps cleanly onto Qdrant or pgvector if you scale up.
- Switching embedding providers changes vector dimensions; re-index your
  documents after a switch (delete `data/sahpra_index.db` and re-ingest).

## Authentication

The frontend sends a Firebase ID token (`Authorization: Bearer <token>`).

- `REQUIRE_AUTH=false` (default) — open, for local development.
- `REQUIRE_AUTH=true` — every request is verified against Google's public keys
  for `FIREBASE_PROJECT_ID`. No service-account file required.

## Security notes

- Keep all R2 and Gemini credentials in `.env` (git-ignored). They stay
  server-side and are never returned to the browser.
- ZIP ingestion reads entries in memory only, rejects path traversal, and
  enforces per-entry / total size and entry-count limits.
- Turn on `REQUIRE_AUTH` before any non-local deployment.

## Project layout

```
app/
  main.py              FastAPI app, CORS, router wiring
  config.py            Settings from environment
  schemas.py           Pydantic models (camelCase, match frontend types)
  auth.py              Optional Firebase ID-token verification
  logging_conf.py      Logging setup
  routers/             health, documents, chat, r2
  services/            r2_client, extraction, chunking, embeddings,
                       vector_store, gemini, ingest, agent
requirements.txt  Dockerfile  docker-compose.yml  run.sh  .env.example
```
