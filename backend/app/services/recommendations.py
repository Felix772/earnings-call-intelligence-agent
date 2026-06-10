"""
Rule-based stock recommendation scoring.

This module intentionally avoids inventing missing financial numbers. Missing
inputs lower confidence and are surfaced in data_gaps.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from ..db import get_connection
from ..schemas import (
    ImportantFinancialPeriod,
    RecommendationConfig,
    RecommendationResponse,
)
from .financial_data import get_important_data

DIMENSIONS = (
    "growth",
    "profitability",
    "cash_flow",
    "balance_sheet",
    "valuation",
    "transcript_context",
)

DEFAULT_WEIGHTS = {
    "growth": 0.20,
    "profitability": 0.20,
    "cash_flow": 0.18,
    "balance_sheet": 0.16,
    "valuation": 0.14,
    "transcript_context": 0.12,
}


@dataclass
class DimensionScore:
    score: float
    coverage: float
    positives: list[str] = field(default_factory=list)
    negatives: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)


def _avg(scores: list[float]) -> float:
    if not scores:
        return 50.0
    return sum(scores) / len(scores)


def _score_high_good(value: float | None, bands: list[tuple[float, float]], gap: str) -> tuple[float, bool, str | None]:
    if value is None:
        return 50.0, False, gap
    for threshold, score in bands:
        if value >= threshold:
            return score, True, None
    return bands[-1][1], True, None


def _score_low_good(value: float | None, bands: list[tuple[float, float]], gap: str) -> tuple[float, bool, str | None]:
    if value is None:
        return 50.0, False, gap
    for threshold, score in bands:
        if value <= threshold:
            return score, True, None
    return bands[-1][1], True, None


def _pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.1f}%"


def _money(value: float | None) -> str:
    if value is None:
        return "n/a"
    abs_value = abs(value)
    if abs_value >= 1_000_000_000:
        return f"${value / 1_000_000_000:.1f}B"
    if abs_value >= 1_000_000:
        return f"${value / 1_000_000:.1f}M"
    return f"${value:,.0f}"


def rating_from_score(score: float, buy_threshold: float = 75, sell_threshold: float = 45) -> str:
    if score >= buy_threshold:
        return "buy"
    if score < sell_threshold:
        return "sell"
    return "hold"


def normalize_weights(config: RecommendationConfig | None) -> dict[str, float]:
    weights = DEFAULT_WEIGHTS.copy()
    if config:
        weights.update(config.weights)
    total = sum(weights.get(name, 0) for name in DIMENSIONS)
    if total <= 0:
        return DEFAULT_WEIGHTS.copy()
    return {name: weights.get(name, 0) / total for name in DIMENSIONS}


def _score_growth(latest: ImportantFinancialPeriod) -> DimensionScore:
    scores = []
    gaps = []
    coverage = 0

    revenue_score, has_revenue, gap = _score_high_good(
        latest.revenue_growth,
        [(0.20, 95), (0.10, 82), (0.03, 68), (0.0, 55), (-0.10, 35)],
        "revenue growth missing",
    )
    scores.append(revenue_score)
    coverage += int(has_revenue)
    if gap:
        gaps.append(gap)

    income_score, has_income, gap = _score_high_good(
        latest.net_income_growth,
        [(0.20, 90), (0.10, 78), (0.0, 58), (-0.15, 35)],
        "net income growth missing",
    )
    scores.append(income_score)
    coverage += int(has_income)
    if gap:
        gaps.append(gap)

    positives = []
    negatives = []
    if latest.revenue_growth is not None and latest.revenue_growth >= 0.10:
        positives.append(f"Revenue growth is strong at {_pct(latest.revenue_growth)}.")
    elif latest.revenue_growth is not None and latest.revenue_growth < 0:
        negatives.append(f"Revenue declined by {_pct(abs(latest.revenue_growth))}.")
    if latest.net_income_growth is not None and latest.net_income_growth < 0:
        negatives.append(f"Net income growth is negative at {_pct(latest.net_income_growth)}.")

    return DimensionScore(_avg(scores), coverage / 2, positives, negatives, gaps=gaps)


def _score_profitability(latest: ImportantFinancialPeriod) -> DimensionScore:
    scores = []
    gaps = []
    coverage = 0
    for value, bands, gap in [
        (
            latest.net_margin,
            [(0.20, 92), (0.10, 78), (0.03, 60), (0.0, 45), (-1.0, 20)],
            "net margin missing",
        ),
        (
            latest.roe,
            [(0.20, 90), (0.12, 75), (0.05, 60), (0.0, 45), (-1.0, 20)],
            "ROE missing",
        ),
        (
            latest.roa,
            [(0.10, 88), (0.05, 72), (0.02, 58), (0.0, 45), (-1.0, 20)],
            "ROA missing",
        ),
    ]:
        score, has_value, missing = _score_high_good(value, bands, gap)
        scores.append(score)
        coverage += int(has_value)
        if missing:
            gaps.append(missing)

    positives = []
    negatives = []
    if latest.net_margin is not None and latest.net_margin >= 0.10:
        positives.append(f"Net margin is healthy at {_pct(latest.net_margin)}.")
    elif latest.net_margin is not None and latest.net_margin < 0:
        negatives.append(f"Company is currently unprofitable with net margin at {_pct(latest.net_margin)}.")
    if latest.roe is not None and latest.roe >= 0.15:
        positives.append(f"ROE is solid at {_pct(latest.roe)}.")

    return DimensionScore(_avg(scores), coverage / 3, positives, negatives, gaps=gaps)


def _score_cash_flow(latest: ImportantFinancialPeriod) -> DimensionScore:
    scores = []
    gaps = []
    coverage = 0

    fcf_margin_score, has_margin, gap = _score_high_good(
        latest.free_cash_flow_margin,
        [(0.15, 92), (0.08, 78), (0.02, 60), (0.0, 45), (-1.0, 20)],
        "free cash flow margin missing",
    )
    scores.append(fcf_margin_score)
    coverage += int(has_margin)
    if gap:
        gaps.append(gap)

    fcf_score = 50.0
    has_fcf = latest.free_cash_flow is not None
    if has_fcf:
        fcf_score = 70 if latest.free_cash_flow >= 0 else 25
    else:
        gaps.append("free cash flow missing")
    scores.append(fcf_score)
    coverage += int(has_fcf)

    positives = []
    negatives = []
    risks = []
    if latest.free_cash_flow is not None and latest.free_cash_flow > 0:
        positives.append(f"Free cash flow is positive at {_money(latest.free_cash_flow)}.")
    elif latest.free_cash_flow is not None:
        negatives.append(f"Free cash flow is negative at {_money(latest.free_cash_flow)}.")
        risks.append("Negative free cash flow may pressure liquidity or funding needs.")

    return DimensionScore(_avg(scores), coverage / 2, positives, negatives, risks, gaps)


def _score_balance_sheet(latest: ImportantFinancialPeriod) -> DimensionScore:
    scores = []
    gaps = []
    coverage = 0

    current_score, has_current, gap = _score_high_good(
        latest.current_ratio,
        [(2.0, 88), (1.2, 70), (1.0, 55), (0.0, 25)],
        "current ratio missing",
    )
    scores.append(current_score)
    coverage += int(has_current)
    if gap:
        gaps.append(gap)

    debt_score, has_debt, gap = _score_low_good(
        latest.debt_to_equity,
        [(0.5, 85), (1.0, 70), (2.0, 50), (4.0, 30)],
        "debt-to-equity missing",
    )
    scores.append(debt_score)
    coverage += int(has_debt)
    if gap:
        gaps.append(gap)

    positives = []
    negatives = []
    risks = []
    if latest.current_ratio is not None and latest.current_ratio >= 1.5:
        positives.append(f"Current ratio indicates liquidity cushion at {latest.current_ratio:.2f}.")
    elif latest.current_ratio is not None and latest.current_ratio < 1:
        negatives.append(f"Current ratio is below 1.0 at {latest.current_ratio:.2f}.")
        risks.append("Short-term liquidity appears tight based on current ratio.")
    if latest.debt_to_equity is not None and latest.debt_to_equity > 2:
        negatives.append(f"Debt-to-equity is elevated at {latest.debt_to_equity:.2f}.")
        risks.append("High leverage may increase downside risk.")

    return DimensionScore(_avg(scores), coverage / 2, positives, negatives, risks, gaps)


def _score_valuation(latest: ImportantFinancialPeriod) -> DimensionScore:
    scores = []
    gaps = []
    coverage = 0
    for value, bands, gap in [
        (latest.pe_ratio, [(15, 85), (25, 70), (40, 52), (80, 30)], "P/E ratio missing"),
        (
            latest.price_to_sales,
            [(3, 82), (6, 65), (12, 45), (30, 25)],
            "price-to-sales missing",
        ),
        (
            latest.price_to_book,
            [(3, 78), (6, 60), (12, 40), (30, 25)],
            "price-to-book missing",
        ),
    ]:
        score, has_value, missing = _score_low_good(value, bands, gap)
        scores.append(score)
        coverage += int(has_value)
        if missing:
            gaps.append(missing)

    positives = []
    negatives = []
    risks = []
    if latest.pe_ratio is not None and latest.pe_ratio <= 25:
        positives.append(f"P/E ratio is not stretched at {latest.pe_ratio:.1f}.")
    elif latest.pe_ratio is not None and latest.pe_ratio > 40:
        negatives.append(f"P/E ratio is elevated at {latest.pe_ratio:.1f}.")
        risks.append("Valuation risk is elevated based on P/E.")

    return DimensionScore(_avg(scores), coverage / 3, positives, negatives, risks, gaps)


async def _score_transcript_context(symbol: str) -> DimensionScore:
    async with get_connection() as conn:
        row = await conn.fetchrow(
            """
            SELECT r.report_json
            FROM reports r
            JOIN companies c ON c.id = r.company_id
            WHERE c.symbol = $1 AND r.report_type = 'change'
            ORDER BY r.created_at DESC
            LIMIT 1
            """,
            symbol,
        )

    if not row:
        return DimensionScore(
            score=50,
            coverage=0,
            gaps=["no transcript change report found"],
        )

    report_value = row["report_json"]
    report: dict[str, Any] = (
        json.loads(report_value) if isinstance(report_value, str) else report_value
    )
    change_score = report.get("change_score")
    tone = (report.get("tone_shift") or {}).get("direction")
    score = 50.0
    positives = []
    negatives = []
    risks = []

    if isinstance(change_score, (int, float)):
        score = max(0, min(100, float(change_score) * 10))
    if tone == "more_positive":
        score = min(100, score + 10)
        positives.append("Latest transcript change report indicates a more positive tone.")
    elif tone == "more_negative":
        score = max(0, score - 15)
        negatives.append("Latest transcript change report indicates a more negative tone.")
        risks.append("Management tone deteriorated in the latest available transcript analysis.")
    elif tone in {"mixed", "insufficient_evidence"}:
        risks.append("Transcript context is mixed or insufficient.")

    return DimensionScore(score=score, coverage=1, positives=positives, negatives=negatives, risks=risks)


def _summary(symbol: str, rating: str, score: float, confidence: float) -> str:
    return (
        f"{symbol} is rated {rating.upper()} by the rule-based model with a score of "
        f"{score:.1f}/100 and confidence {confidence:.2f}. This output is based on "
        "available synced financial metrics and any existing transcript change report; "
        "it is not personal financial advice."
    )


async def generate_recommendation(
    symbol: str,
    period: str = "quarter",
    limit: int = 4,
    config: RecommendationConfig | None = None,
) -> RecommendationResponse:
    symbol = symbol.strip().upper()
    data = await get_important_data(symbol=symbol, period=period, limit=limit)
    if not data.items:
        return RecommendationResponse(
            symbol=symbol,
            rating="hold",
            score=50.0,
            confidence=0.0,
            summary=(
                f"{symbol} is rated HOLD by default because no synced financial metrics "
                "are available. Run the company sync endpoint first."
            ),
            data_gaps=data.data_gaps,
            important_metrics=[],
            not_personal_financial_advice=True,
        )

    latest = data.items[0]
    dimension_scores = {
        "growth": _score_growth(latest),
        "profitability": _score_profitability(latest),
        "cash_flow": _score_cash_flow(latest),
        "balance_sheet": _score_balance_sheet(latest),
        "valuation": _score_valuation(latest),
        "transcript_context": await _score_transcript_context(symbol),
    }

    weights = normalize_weights(config)
    score = sum(dimension_scores[name].score * weights[name] for name in DIMENSIONS)
    buy_threshold = config.buy_threshold if config else 75
    sell_threshold = config.sell_threshold if config else 45
    rating = rating_from_score(score, buy_threshold, sell_threshold)

    coverage = sum(dimension_scores[name].coverage * weights[name] for name in DIMENSIONS)
    confidence = round(max(0.0, min(1.0, coverage)), 2)

    positives: list[str] = []
    negatives: list[str] = []
    risks: list[str] = []
    gaps: list[str] = list(data.data_gaps)
    for dimension in DIMENSIONS:
        item = dimension_scores[dimension]
        positives.extend(item.positives)
        negatives.extend(item.negatives)
        risks.extend(item.risks)
        gaps.extend(f"{dimension}: {gap}" for gap in item.gaps)

    return RecommendationResponse(
        symbol=symbol,
        rating=rating,
        score=round(score, 1),
        confidence=confidence,
        summary=_summary(symbol, rating, score, confidence),
        positive_factors=positives[:10],
        negative_factors=negatives[:10],
        risk_flags=risks[:10],
        important_metrics=data.items,
        data_gaps=list(dict.fromkeys(gaps)),
        not_personal_financial_advice=True,
    )
