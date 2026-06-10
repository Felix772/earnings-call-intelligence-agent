# Earnings Call Intelligence Agent

AI-powered financial research backend and dashboard for earnings-call analysis, company fundamentals, and rule-based stock research signals. The system syncs financial statements and price history from FMP or Alpha Vantage, stores normalized metrics in PostgreSQL, supports transcript RAG with pgvector and OpenAI embeddings, and surfaces citation-backed Q&A, quarter-over-quarter transcript changes, important financial data, and buy/hold/sell research ratings through FastAPI and a lightweight web UI.

> **Disclaimer**: This tool is for research support only. Any buy/hold/sell output is a rule-based research signal generated from synced data, not personal financial advice, not a trading recommendation, and not a guarantee of future performance. Always consult a qualified financial professional before making investment decisions.

---

## Dashboard

![Earnings Intelligence dashboard](docs/images/financial-console.png)

## Highlights

- Sync company profiles, income statements, balance sheets, cash-flow statements, key metrics, and recent price history from FMP or Alpha Vantage.
- Normalize financial data into PostgreSQL tables and expose important metrics such as revenue, EPS, free cash flow, margins, ROE, ROA, debt, current ratio, and growth.
- Generate rule-based buy/hold/sell research ratings with score, confidence, positive factors, negative factors, risk flags, and explicit data gaps.
- Run transcript RAG over chunked earnings-call text using OpenAI embeddings and pgvector similarity search.
- Use the built-in `http://localhost:8000/ui/` dashboard to sync a ticker, inspect financial data, view trend charts, and generate recommendations.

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
Lightweight UI: `http://localhost:8000/ui/`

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
| `ALPHA_VANTAGE_API_KEY` | No | Alpha Vantage key for transcript and financial data ingestion |
| `FMP_API_KEY` | No | Financial Modeling Prep key for transcript and financial data ingestion |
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

### Sync Company Financial Data

Fetches company profile, financial statements, key metrics, and recent price history
from FMP or Alpha Vantage, then upserts normalized rows into PostgreSQL.

```bash
curl -X POST http://localhost:8000/companies/AAPL/sync \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "auto",
    "period": "both",
    "limit": 5,
    "price_limit": 120
  }'
```

`provider` can be `auto`, `fmp`, or `alpha_vantage`. `auto` prefers FMP when
`FMP_API_KEY` is set, otherwise falls back to Alpha Vantage.
Some FMP plans restrict statement `limit` to 5; the UI defaults to 5 and the
FMP provider retries with 5 when a higher limit is rejected.

---

### Important Financial Data

Returns normalized revenue, net income, EPS, free cash flow, margins, ROE, ROA,
debt, current ratio, growth, and valuation metrics. Missing values are reported
in `data_gaps` and are never fabricated.

```bash
curl "http://localhost:8000/companies/AAPL/important-data?period=quarter&limit=6"
```

Optional query parameters:

| Parameter | Description |
|---|---|
| `period` | `quarter` or `annual` |
| `fiscal_year` | Filter to one fiscal year |
| `fiscal_quarter` | Filter to one fiscal quarter when `period=quarter` |
| `limit` | Number of rows to return |

---

### Rule-Based Recommendation

Generates a rule-based buy/hold/sell research signal using growth, profitability,
cash flow, balance sheet, valuation, and transcript-context dimensions.

```bash
curl -X POST http://localhost:8000/recommendations/AAPL \
  -H "Content-Type: application/json" \
  -d '{
    "period": "quarter",
    "limit": 4,
    "custom_config": {
      "weights": {
        "growth": 0.25,
        "profitability": 0.20,
        "cash_flow": 0.20,
        "balance_sheet": 0.15,
        "valuation": 0.10,
        "transcript_context": 0.10
      },
      "buy_threshold": 75,
      "sell_threshold": 45
    }
  }'
```

Response fields include `rating`, `score`, `confidence`, `summary`,
`positive_factors`, `negative_factors`, `risk_flags`, `important_metrics`,
`data_gaps`, and `not_personal_financial_advice: true`.

---

## UI

Open `http://localhost:8000/ui/` after starting Docker Compose.

The UI supports:

1. Enter a ticker
2. Sync company financial data
3. View important financial metrics
4. Generate a buy/hold/sell rule-based recommendation
5. Inspect loading, success, error, and empty states

---

## New Financial Data Tables

```sql
companies              -- company profile fields and raw provider profile JSON
financial_statements   -- income, balance sheet, and cash-flow statements
financial_metrics      -- normalized metrics used by important-data and scoring
price_history          -- recent daily OHLCV prices
```

---

## Running Tests

```bash
cd backend
pip install -r requirements.txt
pytest tests/ -v
```

Tests cover: health endpoint, chunking behavior, schema validation, prior-quarter logic, important-data gaps, and recommendation scoring helpers. No OpenAI or database calls required.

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
