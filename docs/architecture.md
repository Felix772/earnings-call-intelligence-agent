# Architecture

## System Overview

```
Client (curl / SDK / browser)
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│                   FastAPI Application                      │
│                                                           │
│  GET  /health          → health.py router                 │
│  POST /ingest/local    → ingest.py router                 │
│  POST /ingest/alpha-vantage                               │
│  POST /ingest/fmp      → ingest.py router                 │
│  POST /ask             → ask.py router                    │
│  POST /reports/change  → reports.py router                │
└──────────────┬──────────────────────────────┬────────────┘
               │                              │
    ┌──────────▼──────────┐      ┌────────────▼────────────┐
    │  Ingestion Pipeline │      │    RAG + Report Engine   │
    │  services/          │      │    services/             │
    │  - ingestion.py     │      │    - rag.py              │
    │  - chunking.py      │      │    - reporting.py        │
    │  - embeddings.py    │      │    - llm.py              │
    └──────────┬──────────┘      └────────────┬────────────┘
               │                              │
    ┌──────────▼──────────────────────────────▼────────────┐
    │              PostgreSQL + pgvector                    │
    │                                                       │
    │  companies          transcripts                       │
    │  transcript_chunks  (vector(1536) embedding col)      │
    │  reports                                              │
    └───────────────────────────────────────────────────────┘
               │                              │
    ┌──────────▼──────────┐      ┌────────────▼────────────┐
    │  External Providers │      │    OpenAI API            │
    │  sources/           │      │                         │
    │  - alpha_vantage.py │      │  text-embedding-3-small  │
    │  - fmp.py           │      │  gpt-4.1-mini (default)  │
    └─────────────────────┘      └─────────────────────────┘
```

---

## Component Descriptions

### FastAPI Routes (`backend/app/routes/`)

Thin handlers: validate request → call service → return response. No business logic lives here.

### Ingestion Pipeline

1. **sources/**: fetch raw transcript text from provider APIs (Alpha Vantage, FMP) or receive it directly
2. **services/chunking.py**: splits text into 400–600 word overlapping chunks (60 word overlap) using word boundaries
3. **services/embeddings.py**: calls OpenAI `text-embedding-3-small` in batches of 100, returns `list[list[float]]`
4. **services/ingestion.py**: upserts company → upserts transcript → deletes old chunks → chunks → embeds → bulk inserts chunk rows with vector embeddings

### RAG Flow (`/ask`)

```
User question
    │
    ▼
embed_texts([question])   → OpenAI embeddings API
    │
    ▼
pgvector cosine similarity search
  SELECT ... FROM transcript_chunks
  WHERE company.symbol = ?
  ORDER BY embedding <=> query_vec
  LIMIT top_k
    │
    ▼
Build context block: [C1] (XYZ 2025Q4) speaker: content...
    │
    ▼
LLM prompt with citation requirement  → OpenAI chat API
    │
    ▼
Answer text + Citation list
```

The LLM is instructed to cite only from retrieved chunks and to acknowledge uncertainty explicitly.

### Report Generation Flow (`/reports/change`)

```
Request: symbol, fiscal_year, fiscal_quarter
    │
    ▼
Resolve current transcript + prior quarter transcript
(prior = Q-1; Q1 → Q4 of previous year)
    │
    ▼
Load up to 20 chunks from each transcript (by chunk_index order)
Label current chunks CUR1, CUR2...
Label prior chunks PRI1, PRI2...
    │
    ▼
Build LLM prompt with both evidence blocks
    │
    ▼
generate_json(system_prompt, user_prompt)
  → LLM produces strict JSON change report
    │
    ▼
Pydantic validation (ChangeReportData)
  → graceful fallback if LLM output is partially malformed
    │
    ▼
Persist to reports table (report_json JSONB)
    │
    ▼
Return ReportChangeResponse (report_id + structured data)
```

---

## Database Schema

```sql
companies         -- symbol registry
transcripts       -- one row per company × fiscal_year × fiscal_quarter
transcript_chunks -- chunked text + embeddings (vector(1536))
reports           -- saved change report JSON
```

The pgvector IVFFlat index on `transcript_chunks.embedding` enables fast approximate nearest-neighbor search. Index is created on startup; for large datasets, rebuild with `VACUUM ANALYZE` after bulk ingestion.

---

## Key Design Decisions

| Decision | Rationale |
|---|---|
| Raw SQL (asyncpg) over ORM | Explicit control over pgvector cast syntax; avoids ORM vector type mapping complexity |
| Schema init on startup | Appropriate for MVP; replace with Alembic for production |
| Pydantic defensive parse for reports | LLM JSON is not guaranteed to be perfectly formed; graceful fallback prevents 500 errors |
| Batched embeddings | OpenAI allows up to 2048 inputs; batching 100 at a time gives headroom and keeps memory bounded |
| 500w/60w chunk overlap | Preserves context across chunk boundaries without excessive duplication |
| No trading recommendations anywhere | Enforced in LLM system prompts and never derived from the tool |
