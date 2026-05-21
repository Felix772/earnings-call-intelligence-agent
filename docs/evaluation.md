# Evaluation Guide

This document describes how to measure the quality of the Earnings Call Intelligence Agent across retrieval, generation, citation, latency, and cost dimensions.

---

## 1. Retrieval Hit Rate

**Goal**: Verify that relevant chunks are being surfaced for a given question.

**Method**:
1. For a known transcript, identify 5–10 "gold" passages that clearly answer a test question.
2. Call `POST /ask` with that question and `top_k=10`.
3. Check how many gold passages appear in `citations`.

**Metric**: `hits / total_gold_passages`

**Target**: ≥ 0.7 hit rate for domain-specific questions

**Script example**:
```python
gold_snippets = ["enterprise demand accelerated", "gross margin was 61.2"]
response = requests.post("/ask", json={"symbol": "XYZ", "question": "...", "top_k": 10})
citation_texts = [c["content"] for c in response.json()["citations"]]
hits = sum(1 for g in gold_snippets if any(g in c for c in citation_texts))
hit_rate = hits / len(gold_snippets)
```

---

## 2. Citation Quality

**Goal**: Ensure the LLM answer only cites chunks that are actually returned in citations.

**Checks**:
- Every `[C{n}]` reference in `answer` corresponds to a citation in the `citations` list
- Citations are from the correct symbol
- Speaker attribution is correct when present

**Automated check**:
```python
import re
answer = response.json()["answer"]
cited_ids = set(re.findall(r'\[C(\d+)\]', answer))
returned_ids = {c["id"].lstrip("C") for c in response.json()["citations"]}
assert cited_ids.issubset(returned_ids), f"Hallucinated citations: {cited_ids - returned_ids}"
```

---

## 3. Groundedness

**Goal**: Verify the answer does not contain claims not supported by retrieved chunks.

**Method** (manual): For each claim in the answer, locate the supporting citation. Mark as:
- **Grounded**: claim directly supported by a cited chunk
- **Inferred**: reasonable inference from cited evidence (acceptable with hedging language)
- **Hallucinated**: no supporting evidence in citations (failure)

**LLM-as-judge approach**:
```
PROMPT: Given these transcript chunks [citations], does the following answer contain any claims 
not supported by the chunks? Rate groundedness 1–5 and list any unsupported claims.
ANSWER: [answer]
```

**Target**: 0 hallucinated claims; ≥ 4/5 groundedness score.

---

## 4. Change Report Quality

**Manual checklist** for `POST /reports/change`:

- [ ] `executive_summary` summarizes the most important changes in 2–4 sentences
- [ ] `change_score` feels calibrated (1 = minimal, 10 = dramatic)
- [ ] `tone_shift.direction` matches the actual sentiment difference between calls
- [ ] Every `key_change` has both a `current_observation` and `prior_observation`
- [ ] At least one `key_change` per major theme present in the transcript (Demand, Margins, Guidance)
- [ ] `risk_flags` are grounded and not fabricated
- [ ] No buy/sell/hold recommendations appear anywhere in the report
- [ ] `follow_up_questions_for_analyst` are actionable and specific
- [ ] All major claims have CUR/PRI citations

---

## 5. Latency

**Measure** end-to-end response times:

| Endpoint | Target p50 | Target p95 |
|---|---|---|
| `GET /health` | < 50ms | < 100ms |
| `POST /ask` | < 3s | < 8s |
| `POST /reports/change` | < 8s | < 20s |
| `POST /ingest/local` (medium transcript) | < 15s | < 30s |

**Bottlenecks to watch**:
- OpenAI embedding API latency (batch size tuning)
- pgvector index scan (add IVFFlat index, tune `lists` and `probes`)
- LLM generation (model selection, prompt length)

---

## 6. Cost Per Report

**Track per `POST /reports/change`**:

| Item | Estimate |
|---|---|
| Embedding query vector | ~$0.00002 |
| Embedding 20 ingestion chunks (one-time at ingest) | ~$0.0001 |
| Change report LLM call (gpt-4.1-mini, ~4k tokens) | ~$0.002 |
| Ask LLM call (gpt-4.1-mini, ~2k tokens) | ~$0.001 |

**Total per report**: ~$0.003 with gpt-4.1-mini

Use OpenAI usage API or a token-counting middleware to track actual costs.

---

## 7. Manual Evaluation Checklist

Run this checklist after loading synthetic data with `./scripts/load_synthetic.sh`:

```
[ ] /health returns {"status": "ok"}
[ ] /ingest/local for XYZ Q3 returns chunk_count > 0
[ ] /ingest/local for XYZ Q4 returns chunk_count > 0
[ ] /ask "What changed in demand?" returns answer mentioning demand improvement
[ ] /ask answer contains at least one [C{n}] citation
[ ] /ask citations list is non-empty and symbols match XYZ
[ ] /reports/change for XYZ 2025Q4 returns valid JSON
[ ] change_score is between 1 and 10
[ ] tone_shift.direction is "more_positive" (Q4 was more optimistic than Q3)
[ ] key_changes contains at least one Demand and one Margins theme
[ ] risk_flags mentions supply constraints (present in Q4 synthetic data)
[ ] No text anywhere says "buy", "sell", "hold", or "recommend purchasing"
[ ] follow_up_questions_for_analyst list is non-empty
```
