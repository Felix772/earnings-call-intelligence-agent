from app.schemas import RecommendationConfig
from app.services.financial_data import period_data_gaps
from app.services.recommendations import normalize_weights, rating_from_score


def test_rating_from_score_thresholds():
    assert rating_from_score(75) == "buy"
    assert rating_from_score(45) == "hold"
    assert rating_from_score(44.9) == "sell"


def test_rating_from_score_custom_thresholds():
    assert rating_from_score(80, buy_threshold=85, sell_threshold=30) == "hold"
    assert rating_from_score(29, buy_threshold=85, sell_threshold=30) == "sell"


def test_normalize_weights_sums_to_one():
    weights = normalize_weights(RecommendationConfig(weights={"growth": 2, "valuation": 1}))
    assert round(sum(weights.values()), 6) == 1
    assert weights["growth"] > weights["valuation"]


def test_normalize_weights_falls_back_when_total_zero():
    weights = normalize_weights(
        RecommendationConfig(
            weights={
                "growth": 0,
                "profitability": 0,
                "cash_flow": 0,
                "balance_sheet": 0,
                "valuation": 0,
                "transcript_context": 0,
            }
        )
    )
    assert round(sum(weights.values()), 6) == 1


def test_period_data_gaps_lists_missing_fields():
    gaps = period_data_gaps(
        {
            "period": "quarter",
            "fiscal_year": 2025,
            "fiscal_quarter": 4,
            "revenue": 100,
            "net_income": None,
            "eps": None,
            "free_cash_flow": 20,
            "net_margin": None,
            "roe": None,
            "roa": None,
            "total_debt": 10,
            "current_ratio": 1.5,
            "revenue_growth": None,
        }
    )
    assert "net income missing for 2025Q4" in gaps
    assert "revenue growth missing for 2025Q4" in gaps
