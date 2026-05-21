# Earnings Intelligence Skill

## Purpose

The Earnings Intelligence Skill enables an AI agent to query and analyze earnings call transcripts stored in the Earnings Call Intelligence Agent service. It provides grounded, citation-backed research support for financial analysts.

This skill does NOT provide investment advice, trading recommendations, or buy/sell/hold signals.

---

## Actions

### `ask_earnings_question`

Answer a research question about one or more earnings calls using RAG-based retrieval.

**When to use**: Analyst wants to know what management said about a topic (demand, pricing, margins, guidance, competition, headcount) across available quarters.

**Input**:
```json
{
  "symbol": "XYZ",
  "question": "What did management say about pricing power and margin sustainability?",
  "top_k": 8
}
```

**Output**:
```json
{
  "answer": "Management described pricing power as strong in enterprise... [C1][C2]",
  "citations": [
    {
      "id": "C1",
      "symbol": "XYZ",
      "fiscal_year": 2025,
      "fiscal_quarter": 4,
      "speaker": "CEO SARAH CHEN",
      "content": "..."
    }
  ]
}
```

**API endpoint**: `POST {EARNINGS_AGENT_API_BASE}/ask`

---

### `generate_change_report`

Compare the most recent earnings call to the prior quarter and produce a structured analysis of changes in tone, guidance, demand, margins, and risk signals.

**When to use**: Analyst wants a structured quarter-over-quarter delta report for a ticker after new earnings are published.

**Input**:
```json
{
  "symbol": "XYZ",
  "fiscal_year": 2025,
  "fiscal_quarter": 4
}
```

**Output**: Structured JSON report containing:
- `executive_summary`
- `change_score` (1–10)
- `tone_shift` with direction and evidence
- `key_changes` per theme (Demand, Margins, Guidance, etc.)
- `risk_flags` with severity
- `follow_up_questions_for_analyst`

**API endpoint**: `POST {EARNINGS_AGENT_API_BASE}/reports/change`

---

## Required Environment

| Variable | Required | Description |
|---|---|---|
| `EARNINGS_AGENT_API_BASE` | Yes | Base URL of the Earnings Agent API (e.g. `http://localhost:8000`) |
| `EARNINGS_AGENT_API_KEY` | No | Optional bearer token if API auth is enabled |

---

## Inputs Summary

| Action | Required Fields | Optional Fields |
|---|---|---|
| `ask_earnings_question` | `symbol`, `question` | `top_k` (default 8) |
| `generate_change_report` | `symbol`, `fiscal_year`, `fiscal_quarter` | — |

---

## Outputs Summary

| Action | Output |
|---|---|
| `ask_earnings_question` | `answer` (string with inline [Cn] citations), `citations` (list) |
| `generate_change_report` | `report_id`, `report` (structured JSON), fiscal period metadata |

---

## Safety Boundary

This skill MUST NOT:
- Generate buy, sell, or hold recommendations
- Predict stock price movements
- Speculate about market impact
- Present analysis as investment advice

If asked about investment decisions, the skill should respond:
> "This tool provides research support only. It does not give investment advice. Please consult a qualified financial professional."

All answers must be grounded in transcript evidence with explicit citations. When evidence is insufficient, the skill must say so.

---

## Error Handling

| Error | Cause | Resolution |
|---|---|---|
| 404 Not Found | Symbol has no ingested transcripts | Ingest transcripts first via `/ingest/*` |
| 400 Bad Request | Missing API key for provider | Set the relevant key in `.env` |
| 422 Unprocessable | Invalid request fields | Check field types and ranges |
