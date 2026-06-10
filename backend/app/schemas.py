from datetime import date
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

# Financial Data

Period = Literal["annual", "quarter"]
SyncPeriod = Literal["annual", "quarter", "both"]
FinancialProviderName = Literal["auto", "fmp", "alpha_vantage"]


class CompanySyncRequest(BaseModel):
    provider: FinancialProviderName = "auto"
    period: SyncPeriod = "both"
    limit: int = Field(default=5, ge=1, le=40)
    price_limit: int = Field(default=120, ge=1, le=1000)


class CompanySyncResponse(BaseModel):
    symbol: str
    provider: str
    profile_synced: bool
    statements_synced: dict[str, int]
    metrics_synced: int
    prices_synced: int
    data_gaps: list[str] = Field(default_factory=list)


class ImportantFinancialPeriod(BaseModel):
    period: Period
    fiscal_year: int
    fiscal_quarter: Optional[int] = None
    fiscal_date: Optional[date] = None
    revenue: Optional[float] = None
    revenue_growth: Optional[float] = None
    net_income: Optional[float] = None
    net_income_growth: Optional[float] = None
    eps: Optional[float] = None
    free_cash_flow: Optional[float] = None
    free_cash_flow_margin: Optional[float] = None
    gross_margin: Optional[float] = None
    operating_margin: Optional[float] = None
    net_margin: Optional[float] = None
    roe: Optional[float] = None
    roa: Optional[float] = None
    debt: Optional[float] = None
    current_ratio: Optional[float] = None
    debt_to_equity: Optional[float] = None
    pe_ratio: Optional[float] = None
    price_to_sales: Optional[float] = None
    price_to_book: Optional[float] = None
    market_cap: Optional[float] = None
    data_gaps: list[str] = Field(default_factory=list)


class ImportantDataResponse(BaseModel):
    symbol: str
    company_name: Optional[str] = None
    period: Period
    items: list[ImportantFinancialPeriod] = Field(default_factory=list)
    data_gaps: list[str] = Field(default_factory=list)


# Recommendations

class RecommendationConfig(BaseModel):
    weights: dict[
        Literal[
            "growth",
            "profitability",
            "cash_flow",
            "balance_sheet",
            "valuation",
            "transcript_context",
        ],
        float,
    ] = Field(default_factory=dict)
    buy_threshold: float = Field(default=75, ge=0, le=100)
    sell_threshold: float = Field(default=45, ge=0, le=100)

    @field_validator("weights")
    @classmethod
    def weights_non_negative(cls, value: dict[str, float]) -> dict[str, float]:
        for name, weight in value.items():
            if weight < 0:
                raise ValueError(f"Weight for {name} must be non-negative")
        return value


class RecommendationRequest(BaseModel):
    period: Period = "quarter"
    limit: int = Field(default=4, ge=1, le=20)
    custom_config: Optional[RecommendationConfig] = None


class RecommendationResponse(BaseModel):
    symbol: str
    rating: Literal["buy", "hold", "sell"]
    score: float
    confidence: float = Field(..., ge=0, le=1)
    summary: str
    positive_factors: list[str] = Field(default_factory=list)
    negative_factors: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
    important_metrics: list[ImportantFinancialPeriod] = Field(default_factory=list)
    data_gaps: list[str] = Field(default_factory=list)
    not_personal_financial_advice: bool = True


class HealthResponse(BaseModel):
    status: str = "ok"
