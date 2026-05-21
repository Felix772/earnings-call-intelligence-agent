"""
Change-report generation: load chunks from current + prior quarters,
call LLM for structured analysis, persist report, return structured data.
"""
import json
import logging
from uuid import UUID

from pydantic import ValidationError

from ..db import get_connection
from ..schemas import ChangeReportData
from .llm import generate_json

logger = logging.getLogger(__name__)

CHUNKS_PER_TRANSCRIPT = 20  # how many representative chunks to include

SYSTEM_PROMPT = """You are a cautious financial research assistant supporting sell-side and buy-side analysts.
Your job is to compare two earnings call transcripts and identify meaningful changes in tone, guidance, demand, margins, risks, and other key themes.

STRICT RULES:
- Do NOT make buy, sell, or hold recommendations under any circumstances.
- Do NOT speculate about future stock price movements.
- Ground every claim in the transcript evidence provided (CUR/PRI citations).
- Say "insufficient_evidence" for tone direction when the evidence is ambiguous or missing.
- Be specific, concise, and evidence-driven.
- Your response must be a single valid JSON object matching the schema exactly.

REPORT SCHEMA:
{
  "executive_summary": "<2-4 sentence summary of the most important changes>",
  "change_score": <integer 1-10, where 1 = minimal change, 10 = dramatic change>,
  "tone_shift": {
    "direction": "<more_positive | more_negative | mixed | unchanged | insufficient_evidence>",
    "explanation": "<explanation citing evidence>",
    "evidence": ["<citation ids like CUR1, PRI2>"]
  },
  "key_changes": [
    {
      "theme": "<Demand | Margins | Guidance | Costs | Supply | Competition | Customer Behavior | Other>",
      "current_observation": "<what the current call said>",
      "prior_observation": "<what the prior call said>",
      "why_it_matters": "<analytical significance>",
      "quote_citations": ["<CUR1>", "<PRI1>"]
    }
  ],
  "risk_flags": [
    {
      "risk": "<risk name>",
      "severity": "<low | medium | high>",
      "explanation": "<explanation>",
      "quote_citations": ["<CUR2>"]
    }
  ],
  "follow_up_questions_for_analyst": ["<question string>"]
}
"""


def _prior_quarter(fiscal_year: int, fiscal_quarter: int) -> tuple[int, int]:
    """Return (year, quarter) for the immediately preceding quarter."""
    if fiscal_quarter == 1:
        return fiscal_year - 1, 4
    return fiscal_year, fiscal_quarter - 1


async def generate_change_report(
    symbol: str,
    fiscal_year: int,
    fiscal_quarter: int,
) -> dict:
    """
    Build and persist a change report comparing the given quarter to the prior one.
    Returns a dict with report_id, symbol, fiscal info, prior fiscal info, and the report data.
    """
    prior_year, prior_quarter = _prior_quarter(fiscal_year, fiscal_quarter)

    async with get_connection() as conn:
        # Resolve company
        company_row = await conn.fetchrow(
            "SELECT id FROM companies WHERE symbol = $1", symbol
        )
        if not company_row:
            raise ValueError(f"No data found for symbol {symbol!r}. Please ingest transcripts first.")
        company_id: UUID = company_row["id"]

        # Resolve current transcript
        cur_row = await conn.fetchrow(
            """
            SELECT id FROM transcripts
            WHERE company_id = $1 AND fiscal_year = $2 AND fiscal_quarter = $3
            """,
            company_id,
            fiscal_year,
            fiscal_quarter,
        )
        if not cur_row:
            raise ValueError(
                f"No transcript found for {symbol} {fiscal_year}Q{fiscal_quarter}."
            )
        cur_transcript_id: UUID = cur_row["id"]

        # Resolve prior transcript (optional)
        prior_row = await conn.fetchrow(
            """
            SELECT id FROM transcripts
            WHERE company_id = $1 AND fiscal_year = $2 AND fiscal_quarter = $3
            """,
            company_id,
            prior_year,
            prior_quarter,
        )
        prior_transcript_id: UUID | None = prior_row["id"] if prior_row else None

        # Load representative chunks from current
        cur_chunks = await conn.fetch(
            """
            SELECT chunk_index, content, speaker
            FROM transcript_chunks
            WHERE transcript_id = $1
            ORDER BY chunk_index
            LIMIT $2
            """,
            cur_transcript_id,
            CHUNKS_PER_TRANSCRIPT,
        )

        # Load representative chunks from prior (if available)
        prior_chunks = []
        if prior_transcript_id:
            prior_chunks = await conn.fetch(
                """
                SELECT chunk_index, content, speaker
                FROM transcript_chunks
                WHERE transcript_id = $1
                ORDER BY chunk_index
                LIMIT $2
                """,
                prior_transcript_id,
                CHUNKS_PER_TRANSCRIPT,
            )

    # Build evidence block
    cur_labeled = [
        f"[CUR{i + 1}] {row['content']}" for i, row in enumerate(cur_chunks)
    ]
    prior_labeled = [
        f"[PRI{i + 1}] {row['content']}" for i, row in enumerate(prior_chunks)
    ]

    current_quarter_label = f"{fiscal_year} Q{fiscal_quarter}"
    prior_quarter_label = f"{prior_year} Q{prior_quarter}"

    user_prompt = f"""Compare the following earnings call excerpts for {symbol}.

CURRENT QUARTER ({current_quarter_label}):
{chr(10).join(cur_labeled) if cur_labeled else "No transcript available."}

PRIOR QUARTER ({prior_quarter_label}):
{chr(10).join(prior_labeled) if prior_labeled else "No prior transcript available — mark tone_shift direction as insufficient_evidence and note missing data."}

Produce the JSON change report per the schema. Every major claim must cite at least one CUR or PRI evidence tag.
Do NOT produce buy/sell/hold recommendations.
"""

    raw_report = await generate_json(SYSTEM_PROMPT, user_prompt)

    # Validate and normalize with Pydantic (defensive parse)
    try:
        report_data = ChangeReportData.model_validate(raw_report)
    except ValidationError as exc:
        logger.warning("LLM report failed strict validation, using raw: %s", exc)
        # Attempt graceful fallback — keep raw dict but coerce required fields
        raw_report.setdefault("executive_summary", "Unable to generate summary.")
        raw_report.setdefault("change_score", 1)
        raw_report.setdefault("tone_shift", {"direction": "insufficient_evidence", "explanation": "", "evidence": []})
        raw_report.setdefault("key_changes", [])
        raw_report.setdefault("risk_flags", [])
        raw_report.setdefault("follow_up_questions_for_analyst", [])
        report_data = ChangeReportData.model_validate(raw_report)

    # Persist report
    async with get_connection() as conn:
        report_row = await conn.fetchrow(
            """
            INSERT INTO reports (company_id, current_transcript_id, prior_transcript_id, report_type, report_json)
            VALUES ($1, $2, $3, $4, $5::jsonb)
            RETURNING id
            """,
            company_id,
            cur_transcript_id,
            prior_transcript_id,
            "change",
            json.dumps(report_data.model_dump()),
        )
        report_id: UUID = report_row["id"]

    return {
        "report_id": report_id,
        "symbol": symbol,
        "fiscal_year": fiscal_year,
        "fiscal_quarter": fiscal_quarter,
        "prior_fiscal_year": prior_year if prior_transcript_id else None,
        "prior_fiscal_quarter": prior_quarter if prior_transcript_id else None,
        "report": report_data,
    }
