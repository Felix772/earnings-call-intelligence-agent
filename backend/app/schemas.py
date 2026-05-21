from typing import Any, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


# ── Ingest ────────────────────────────────────────────────────────────────────

class IngestLocalRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=20)
    company_name: Optional[str] = None
    fiscal_year: int = Field(..., ge=1990, le=2100)
    fiscal_quarter: int = Field(..., ge=1, le=4)
    source: str = Field(default="local")
    transcript_text: str = Field(..., min_length=10)

    @field_validator("symbol")
    @classmethod
    def symbol_upper(cls, v: str) -> str:
        return v.strip().upper()


class IngestProviderRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=20)
    fiscal_year: int = Field(..., ge=1990, le=2100)
    fiscal_quarter: int = Field(..., ge=1, le=4)

    @field_validator("symbol")
    @classmethod
    def symbol_upper(cls, v: str) -> str:
        return v.strip().upper()


class IngestResponse(BaseModel):
    transcript_id: UUID
    symbol: str
    fiscal_year: int
    fiscal_quarter: int
    chunk_count: int


# ── Ask ───────────────────────────────────────────────────────────────────────

class AskRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=20)
    question: str = Field(..., min_length=3)
    top_k: int = Field(default=8, ge=1, le=30)

    @field_validator("symbol")
    @classmethod
    def symbol_upper(cls, v: str) -> str:
        return v.strip().upper()


class Citation(BaseModel):
    id: str
    symbol: str
    fiscal_year: int
    fiscal_quarter: int
    speaker: Optional[str] = None
    content: str


class AskResponse(BaseModel):
    answer: str
    citations: list[Citation]


# ── Reports ───────────────────────────────────────────────────────────────────

class ReportChangeRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=20)
    fiscal_year: int = Field(..., ge=1990, le=2100)
    fiscal_quarter: int = Field(..., ge=1, le=4)

    @field_validator("symbol")
    @classmethod
    def symbol_upper(cls, v: str) -> str:
        return v.strip().upper()


class ToneShift(BaseModel):
    direction: Literal["more_positive", "more_negative", "mixed", "unchanged", "insufficient_evidence"]
    explanation: str
    evidence: list[str] = []


class KeyChange(BaseModel):
    theme: str
    current_observation: str
    prior_observation: str
    why_it_matters: str
    quote_citations: list[str] = []


class RiskFlag(BaseModel):
    risk: str
    severity: Literal["low", "medium", "high"]
    explanation: str
    quote_citations: list[str] = []


class ChangeReportData(BaseModel):
    executive_summary: str
    change_score: int = Field(..., ge=1, le=10)
    tone_shift: ToneShift
    key_changes: list[KeyChange] = []
    risk_flags: list[RiskFlag] = []
    follow_up_questions_for_analyst: list[str] = []


class ReportChangeResponse(BaseModel):
    report_id: UUID
    symbol: str
    fiscal_year: int
    fiscal_quarter: int
    prior_fiscal_year: Optional[int]
    prior_fiscal_quarter: Optional[int]
    report: ChangeReportData


# ── Health ────────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str = "ok"
