# API Reference

Base URL: `http://localhost:8000`
Interactive docs: `http://localhost:8000/docs`

---

## GET /health

Returns service health.

**Response 200**
```json
{"status": "ok"}
```

---

## POST /ingest/local

Ingest a transcript from raw text (no external API key needed).

**Request**
```json
{
  "symbol": "XYZ",
  "company_name": "Example Corp",
  "fiscal_year": 2025,
  "fiscal_quarter": 4,
  "source": "local",
  "transcript_text": "CEO: Good afternoon..."
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `symbol` | string | Yes | Ticker. Normalized to uppercase. Max 20 chars. |
| `company_name` | string | No | Stored for reference |
| `fiscal_year` | integer | Yes | 1990–2100 |
| `fiscal_quarter` | integer | Yes | 1–4 |
| `source` | string | No | Defaults to `"local"` |
| `transcript_text` | string | Yes | Min 10 chars |

**Response 200**
```json
{
  "transcript_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "symbol": "XYZ",
  "fiscal_year": 2025,
  "fiscal_quarter": 4,
  "chunk_count": 14
}
```

**Behavior**: Upserts company and transcript. Replaces any existing chunks for this quarter.

---

## POST /ingest/alpha-vantage

Fetch and ingest from Alpha Vantage. Requires `ALPHA_VANTAGE_API_KEY`.

**Request**
```json
{
  "symbol": "IBM",
  "fiscal_year": 2024,
  "fiscal_quarter": 1
}
```

**Response 200**: Same as `/ingest/local`

**Error 400**: Returns `{"detail": "ALPHA_VANTAGE_API_KEY is not set..."}` when key is missing or provider returns an error.

---

## POST /ingest/fmp

Fetch and ingest from Financial Modeling Prep. Requires `FMP_API_KEY`.

**Request**
```json
{
  "symbol": "AAPL",
  "fiscal_year": 2020,
  "fiscal_quarter": 3
}
```

**Response 200**: Same as `/ingest/local`

**Error 400**: Returns `{"detail": "FMP_API_KEY is not set..."}` when key is missing or provider returns an error.

---

## POST /ask

Answer a research question using RAG over stored transcripts.

**Request**
```json
{
  "symbol": "XYZ",
  "question": "What changed in demand and margin commentary?",
  "top_k": 8
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `symbol` | string | Yes | Must have ingested transcripts |
| `question` | string | Yes | Min 3 chars |
| `top_k` | integer | No | 1–30, default 8 |

**Response 200**
```json
{
  "answer": "In Q4 2025, enterprise demand accelerated with deal volumes up 27% [C1]. Gross margins recovered to 64.8% [C3], compared to 61.2% in Q3 [C2]...",
  "citations": [
    {
      "id": "C1",
      "symbol": "XYZ",
      "fiscal_year": 2025,
      "fiscal_quarter": 4,
      "speaker": null,
      "content": "Enterprise demand accelerated meaningfully during the quarter..."
    },
    {
      "id": "C2",
      "symbol": "XYZ",
      "fiscal_year": 2025,
      "fiscal_quarter": 3,
      "speaker": "CFO DAVID PARK",
      "content": "Gross margin was 61.2 percent..."
    }
  ]
}
```

**Error 404**: No transcripts found for the given symbol.

---

## POST /reports/change

Generate a structured change report comparing a quarter to its prior quarter.

**Request**
```json
{
  "symbol": "XYZ",
  "fiscal_year": 2025,
  "fiscal_quarter": 4
}
```

**Prior quarter resolution**:
- Q1 → Q4 of previous year
- Q2 → Q1 same year
- Q3 → Q2 same year
- Q4 → Q3 same year

**Response 200**
```json
{
  "report_id": "uuid",
  "symbol": "XYZ",
  "fiscal_year": 2025,
  "fiscal_quarter": 4,
  "prior_fiscal_year": 2025,
  "prior_fiscal_quarter": 3,
  "report": {
    "executive_summary": "Q4 showed strong recovery with enterprise demand up 27% and gross margins expanding 360bps sequentially.",
    "change_score": 8,
    "tone_shift": {
      "direction": "more_positive",
      "explanation": "Management expressed confidence in demand recovery and margin sustainability [CUR1, PRI1].",
      "evidence": ["CUR1", "PRI1"]
    },
    "key_changes": [
      {
        "theme": "Demand",
        "current_observation": "Enterprise deals up 27% YoY, deal values expanding [CUR2]",
        "prior_observation": "Demand softened, elongated sales cycles, Q3 misses [PRI2]",
        "why_it_matters": "Demand recovery validates Q3 was transient rather than structural.",
        "quote_citations": ["CUR2", "PRI2"]
      }
    ],
    "risk_flags": [
      {
        "risk": "Supply constraints in hardware-attached products",
        "severity": "low",
        "explanation": "$9M hardware revenue deferred due to component shortage [CUR3]",
        "quote_citations": ["CUR3"]
      }
    ],
    "follow_up_questions_for_analyst": [
      "Are the supply constraint remediation agreements with alternative vendors locked in at favorable pricing?",
      "What is the Q1 2026 enterprise pipeline coverage ratio?"
    ]
  }
}
```

**Error 404**: Transcript not found for the requested symbol/quarter.

---

## Error Responses

All endpoints use standard FastAPI error format:

```json
{"detail": "Human-readable error message"}
```

Common HTTP status codes:
- `400` — Bad request (invalid provider, missing API key)
- `404` — Resource not found (symbol not ingested)
- `422` — Validation error (invalid request body)
- `500` — Internal server error
