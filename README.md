# Earnings Call Intelligence Agent

AI-powered research workflow for earnings call transcripts. Ingests calls via local upload or third-party providers, indexes chunks with RAG (pgvector + OpenAI embeddings), and surfaces quarter-over-quarter changes in tone, demand, margins, guidance, and risk signals through a clean FastAPI.

> **Disclaimer**: This tool is for research support only. It does not and cannot provide investment advice, trading recommendations, or buy/sell/hold signals. Always consult a qualified financial professional before making investment decisions.

---

## Architecture

```
┌─────────────────────────────────────────┐
│              FastAPI (port 8000)         │
│  /health  /ingest/*  /ask  /reports/*   │
└────────────────────┬────────────────────┘
                     │
         ┌───────────┴──────────┐
         │                      │
   ┌─────▼──────┐       ┌───────▼──────┐
   │ Ingestion  │       │  RAG / LLM   │
   │  Pipeline  │       │   Services   │
   └─────┬──────┘       └───────┬──────┘
         │                      │
   ┌─────▼──────────────────────▼──────┐
   │         PostgreSQL + pgvector      │
   │  companies / transcripts /        │
   │  transcript_chunks / reports      │
   └───────────────────────────────────┘
         │                      │
   ┌─────▼──────┐       ┌───────▼──────┐
   │  OpenAI    │       │  Providers   │
   │ Embeddings │       │  AV / FMP    │
   └────────────┘       └──────────────┘
```

**Ingestion flow**: text → chunker (500w / 60w overlap) → embed_texts (OpenAI) → pgvector store

**RAG / ask flow**: question → embed → cosine similarity search → top-k chunks → LLM with citation requirement

**Report flow**: load chunks for current + prior quarter → label CUR/PRI → LLM structured JSON → validate → persist

---

## Local Setup

### Prerequisites

- Docker + Docker Compose
- An [OpenAI API key](https://platform.openai.com/api-keys)

### 1. Clone and configure

```bash
git clone <repo-url>
cd earnings-call-intelligence

cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

### 2. Start the stack

```bash
docker compose up --build
```

The API will be available at `http://localhost:8000`.  
Interactive docs: `http://localhost:8000/docs`

### 3. Load synthetic sample data

```bash
./scripts/load_synthetic.sh
```

This ingests two synthetic transcripts for ticker `XYZ` (2025 Q3 and Q4), then prints example curl commands.

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | Yes | PostgreSQL connection string |
| `OPENAI_API_KEY` | Yes | OpenAI API key for chat + embeddings |
| `OPENAI_MODEL` | No | Chat model (default: `gpt-4.1-mini`) |
| `OPENAI_EMBEDDING_MODEL` | No | Embedding model (default: `text-embedding-3-small`) |
| `ALPHA_VANTAGE_API_KEY` | No | Alpha Vantage key for transcript ingestion |
| `FMP_API_KEY` | No | Financial Modeling Prep key for transcript ingestion |
| `APP_ENV` | No | Environment tag (default: `local`) |

---

## API Reference

### Health

```bash
curl http://localhost:8000/health
```

Response:
```json
{"status": "ok"}
```

---

### Ingest — local transcript

```bash
curl -X POST http://localhost:8000/ingest/local \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "XYZ",
    "company_name": "Example Corp",
    "fiscal_year": 2025,
    "fiscal_quarter": 4,
    "source": "local",
    "transcript_text": "CEO: Revenue grew strongly this quarter..."
  }'
```

Response:
```json
{
  "transcript_id": "uuid...",
  "symbol": "XYZ",
  "fiscal_year": 2025,
  "fiscal_quarter": 4,
  "chunk_count": 12
}
```

---

### Ingest — Alpha Vantage

Requires `ALPHA_VANTAGE_API_KEY` to be set.

```bash
curl -X POST http://localhost:8000/ingest/alpha-vantage \
  -H "Content-Type: application/json" \
  -d '{"symbol": "IBM", "fiscal_year": 2024, "fiscal_quarter": 1}'
```

---

### Ingest — Financial Modeling Prep

Requires `FMP_API_KEY` to be set.

```bash
curl -X POST http://localhost:8000/ingest/fmp \
  -H "Content-Type: application/json" \
  -d '{"symbol": "AAPL", "fiscal_year": 2020, "fiscal_quarter": 3}'
```

---

### Ask

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "XYZ",
    "question": "What changed in demand and margin commentary?",
    "top_k": 8
  }'
```

Response:
```json
{
  "answer": "Demand strengthened in Q4 [C1], with enterprise deals up 27% [C2]. Gross margins recovered to 64.8% [C3]...",
  "citations": [
    {
      "id": "C1",
      "symbol": "XYZ",
      "fiscal_year": 2025,
      "fiscal_quarter": 4,
      "speaker": null,
      "content": "Enterprise demand accelerated meaningfully..."
    }
  ]
}
```

---

### Change Report

Compares current quarter to the immediately prior quarter.

```bash
curl -X POST http://localhost:8000/reports/change \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "XYZ",
    "fiscal_year": 2025,
    "fiscal_quarter": 4
  }'
```

Response (abbreviated):
```json
{
  "report_id": "uuid...",
  "symbol": "XYZ",
  "fiscal_year": 2025,
  "fiscal_quarter": 4,
  "prior_fiscal_year": 2025,
  "prior_fiscal_quarter": 3,
  "report": {
    "executive_summary": "...",
    "change_score": 8,
    "tone_shift": {
      "direction": "more_positive",
      "explanation": "...",
      "evidence": ["CUR1", "PRI1"]
    },
    "key_changes": [...],
    "risk_flags": [...],
    "follow_up_questions_for_analyst": [...]
  }
}
```

---

## Running Tests

```bash
cd backend
pip install -r requirements.txt
pytest tests/ -v
```

Tests cover: health endpoint, chunking behavior, schema validation, prior-quarter logic. No OpenAI or database calls required.

---

## Next Steps for Production Hardening

1. **Authentication**: Add API key / JWT middleware to all endpoints
2. **Rate limiting**: Protect `/ingest` and `/ask` from abuse
3. **Async task queue**: Move ingestion to Celery/ARQ to avoid request timeouts on large transcripts
4. **IVFFlat index tuning**: Tune `lists` parameter in pgvector index based on data volume
5. **Transcript caching**: Cache provider responses to avoid redundant API calls
6. **Observability**: Add structured logging, tracing (OpenTelemetry), and metrics (Prometheus)
7. **Cost controls**: Add per-request token budgets and LLM usage tracking
8. **Schema migrations**: Replace on-startup DDL with Alembic migrations
9. **Secrets management**: Move from .env to Vault / AWS Secrets Manager
10. **Provider retry logic**: Add exponential backoff on provider HTTP errors
