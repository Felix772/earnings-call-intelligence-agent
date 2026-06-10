"""
Pydantic schema validation tests. No external dependencies.
"""
import pytest
from pydantic import ValidationError

from app.schemas import (
    AskRequest,
    ChangeReportData,
    CompanySyncRequest,
    IngestLocalRequest,
    IngestProviderRequest,
    RecommendationConfig,
    RecommendationRequest,
    ReportChangeRequest,
    ToneShift,
)


# ── IngestLocalRequest ────────────────────────────────────────────────────────

def test_ingest_local_valid():
    req = IngestLocalRequest(
        symbol="aapl",
        fiscal_year=2024,
        fiscal_quarter=3,
        transcript_text="This is a transcript.",
    )
    assert req.symbol == "AAPL"  # uppercased


def test_ingest_local_symbol_stripped_and_uppercased():
    req = IngestLocalRequest(
        symbol="  tsla  ",
        fiscal_year=2023,
        fiscal_quarter=1,
        transcript_text="Some text here.",
    )
    assert req.symbol == "TSLA"


def test_ingest_local_invalid_quarter_low():
    with pytest.raises(ValidationError):
        IngestLocalRequest(symbol="X", fiscal_year=2024, fiscal_quarter=0, transcript_text="text")


def test_ingest_local_invalid_quarter_high():
    with pytest.raises(ValidationError):
        IngestLocalRequest(symbol="X", fiscal_year=2024, fiscal_quarter=5, transcript_text="text")


def test_ingest_local_transcript_too_short():
    with pytest.raises(ValidationError):
        IngestLocalRequest(symbol="X", fiscal_year=2024, fiscal_quarter=1, transcript_text="hi")


def test_ingest_local_invalid_year():
    with pytest.raises(ValidationError):
        IngestLocalRequest(symbol="X", fiscal_year=1800, fiscal_quarter=1, transcript_text="text here")


# ── IngestProviderRequest ─────────────────────────────────────────────────────

def test_ingest_provider_valid():
    req = IngestProviderRequest(symbol="ibm", fiscal_year=2024, fiscal_quarter=2)
    assert req.symbol == "IBM"


def test_ingest_provider_invalid_quarter():
    with pytest.raises(ValidationError):
        IngestProviderRequest(symbol="X", fiscal_year=2024, fiscal_quarter=0)


# ── AskRequest ────────────────────────────────────────────────────────────────

def test_ask_request_valid():
    req = AskRequest(symbol="xyz", question="What changed in margins?", top_k=5)
    assert req.symbol == "XYZ"
    assert req.top_k == 5


def test_ask_request_default_top_k():
    req = AskRequest(symbol="XYZ", question="What changed?")
    assert req.top_k == 8


def test_ask_request_question_too_short():
    with pytest.raises(ValidationError):
        AskRequest(symbol="XYZ", question="hi")


def test_ask_request_top_k_bounds():
    with pytest.raises(ValidationError):
        AskRequest(symbol="XYZ", question="What changed?", top_k=0)
    with pytest.raises(ValidationError):
        AskRequest(symbol="XYZ", question="What changed?", top_k=31)


# ── ReportChangeRequest ───────────────────────────────────────────────────────

def test_report_change_request_valid():
    req = ReportChangeRequest(symbol="msft", fiscal_year=2025, fiscal_quarter=4)
    assert req.symbol == "MSFT"


# ── ChangeReportData ──────────────────────────────────────────────────────────

def test_change_report_data_valid():
    data = ChangeReportData(
        executive_summary="Revenue grew.",
        change_score=5,
        tone_shift=ToneShift(
            direction="more_positive",
            explanation="Management sounded upbeat.",
            evidence=["CUR1"],
        ),
        key_changes=[],
        risk_flags=[],
        follow_up_questions_for_analyst=["Will margins sustain?"],
    )
    assert data.change_score == 5


def test_change_score_bounds():
    with pytest.raises(ValidationError):
        ChangeReportData(
            executive_summary="x",
            change_score=0,
            tone_shift=ToneShift(direction="unchanged", explanation="", evidence=[]),
        )
    with pytest.raises(ValidationError):
        ChangeReportData(
            executive_summary="x",
            change_score=11,
            tone_shift=ToneShift(direction="unchanged", explanation="", evidence=[]),
        )


def test_tone_shift_invalid_direction():
    with pytest.raises(ValidationError):
        ToneShift(direction="bullish", explanation="", evidence=[])


# â”€â”€ Financial data / recommendations â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def test_company_sync_request_defaults():
    req = CompanySyncRequest()
    assert req.provider == "auto"
    assert req.period == "both"
    assert req.limit == 5
    assert req.price_limit == 120


def test_company_sync_request_rejects_invalid_provider():
    with pytest.raises(ValidationError):
        CompanySyncRequest(provider="made_up")


def test_recommendation_request_defaults():
    req = RecommendationRequest()
    assert req.period == "quarter"
    assert req.limit == 4
    assert req.custom_config is None


def test_recommendation_config_rejects_negative_weight():
    with pytest.raises(ValidationError):
        RecommendationConfig(weights={"growth": -1})


def test_recommendation_config_accepts_custom_thresholds():
    cfg = RecommendationConfig(
        weights={"growth": 2, "valuation": 1},
        buy_threshold=80,
        sell_threshold=35,
    )
    assert cfg.weights["growth"] == 2
    assert cfg.buy_threshold == 80


# ── Prior quarter logic (pure Python) ────────────────────────────────────────

def test_prior_quarter_q1_wraps_to_previous_year():
    from app.services.reporting import _prior_quarter
    assert _prior_quarter(2025, 1) == (2024, 4)


def test_prior_quarter_q4_is_q3_same_year():
    from app.services.reporting import _prior_quarter
    assert _prior_quarter(2025, 4) == (2025, 3)


def test_prior_quarter_q2():
    from app.services.reporting import _prior_quarter
    assert _prior_quarter(2025, 2) == (2025, 1)


def test_prior_quarter_q3():
    from app.services.reporting import _prior_quarter
    assert _prior_quarter(2025, 3) == (2025, 2)
