"""
Read normalized financial metrics for API responses and scoring.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from ..db import get_connection
from ..schemas import ImportantDataResponse, ImportantFinancialPeriod

IMPORTANT_FIELDS = {
    "revenue": "revenue",
    "net_income": "net income",
    "eps": "EPS",
    "free_cash_flow": "free cash flow",
    "net_margin": "net margin",
    "roe": "ROE",
    "roa": "ROA",
    "total_debt": "debt",
    "current_ratio": "current ratio",
    "revenue_growth": "revenue growth",
}


def _float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def period_data_gaps(values: dict[str, Any]) -> list[str]:
    gaps = []
    label = f"{values['fiscal_year']}"
    if values.get("period") == "quarter" and values.get("fiscal_quarter"):
        label += f"Q{values['fiscal_quarter']}"
    for field, display in IMPORTANT_FIELDS.items():
        if values.get(field) is None:
            gaps.append(f"{display} missing for {label}")
    return gaps


def row_to_important_period(row: Any) -> ImportantFinancialPeriod:
    values = {
        "period": row["period"],
        "fiscal_year": row["fiscal_year"],
        "fiscal_quarter": row["fiscal_quarter"],
        "fiscal_date": row["fiscal_date"],
        "revenue": _float(row["revenue"]),
        "revenue_growth": _float(row["revenue_growth"]),
        "net_income": _float(row["net_income"]),
        "net_income_growth": _float(row["net_income_growth"]),
        "eps": _float(row["eps"]),
        "free_cash_flow": _float(row["free_cash_flow"]),
        "free_cash_flow_margin": _float(row["free_cash_flow_margin"]),
        "gross_margin": _float(row["gross_margin"]),
        "operating_margin": _float(row["operating_margin"]),
        "net_margin": _float(row["net_margin"]),
        "roe": _float(row["roe"]),
        "roa": _float(row["roa"]),
        "total_debt": _float(row["total_debt"]),
        "current_ratio": _float(row["current_ratio"]),
        "debt_to_equity": _float(row["debt_to_equity"]),
        "pe_ratio": _float(row["pe_ratio"]),
        "price_to_sales": _float(row["price_to_sales"]),
        "price_to_book": _float(row["price_to_book"]),
        "market_cap": _float(row["market_cap"]),
    }
    return ImportantFinancialPeriod(
        period=values["period"],
        fiscal_year=values["fiscal_year"],
        fiscal_quarter=values["fiscal_quarter"] or None,
        fiscal_date=values["fiscal_date"],
        revenue=values["revenue"],
        revenue_growth=values["revenue_growth"],
        net_income=values["net_income"],
        net_income_growth=values["net_income_growth"],
        eps=values["eps"],
        free_cash_flow=values["free_cash_flow"],
        free_cash_flow_margin=values["free_cash_flow_margin"],
        gross_margin=values["gross_margin"],
        operating_margin=values["operating_margin"],
        net_margin=values["net_margin"],
        roe=values["roe"],
        roa=values["roa"],
        debt=values["total_debt"],
        current_ratio=values["current_ratio"],
        debt_to_equity=values["debt_to_equity"],
        pe_ratio=values["pe_ratio"],
        price_to_sales=values["price_to_sales"],
        price_to_book=values["price_to_book"],
        market_cap=values["market_cap"],
        data_gaps=period_data_gaps(values),
    )


async def get_important_data(
    symbol: str,
    period: str = "quarter",
    fiscal_year: int | None = None,
    fiscal_quarter: int | None = None,
    limit: int = 8,
) -> ImportantDataResponse:
    symbol = symbol.strip().upper()
    data_gaps: list[str] = []

    async with get_connection() as conn:
        company = await conn.fetchrow(
            "SELECT id, name FROM companies WHERE symbol = $1",
            symbol,
        )
        if not company:
            return ImportantDataResponse(
                symbol=symbol,
                period=period,
                items=[],
                data_gaps=[f"No company data found for {symbol}. Sync the ticker first."],
            )

        rows = await conn.fetch(
            """
            SELECT
                period, fiscal_year, fiscal_quarter, fiscal_date,
                revenue, revenue_growth, net_income, net_income_growth, eps,
                free_cash_flow, free_cash_flow_margin, gross_margin, operating_margin,
                net_margin, roe, roa, total_debt, current_ratio, debt_to_equity,
                pe_ratio, price_to_sales, price_to_book, market_cap
            FROM financial_metrics
            WHERE company_id = $1
              AND period = $2
              AND ($3::integer IS NULL OR fiscal_year = $3)
              AND ($4::integer IS NULL OR fiscal_quarter = $4)
            ORDER BY fiscal_date DESC NULLS LAST, fiscal_year DESC, fiscal_quarter DESC
            LIMIT $5
            """,
            company["id"],
            period,
            fiscal_year,
            fiscal_quarter or None,
            limit,
        )

    items = [row_to_important_period(row) for row in rows]
    if not items:
        data_gaps.append(
            f"No {period} financial metrics found for {symbol}. Run /companies/{symbol}/sync first."
        )
    for item in items:
        data_gaps.extend(item.data_gaps)

    return ImportantDataResponse(
        symbol=symbol,
        company_name=company["name"],
        period=period,
        items=items,
        data_gaps=data_gaps,
    )
