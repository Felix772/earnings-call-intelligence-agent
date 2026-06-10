"""
Sync company profile, statements, metrics, and price history into Postgres.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

from ..db import get_connection
from ..sources.financial_data import ProviderError, get_financial_provider

STATEMENT_TYPES = ("income", "balance_sheet", "cash_flow")


def _num(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        if value == "" or value.lower() in {"none", "null", "nan", "-"}:
            return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _first_number(raw: dict[str, Any], names: list[str]) -> float | None:
    for name in names:
        value = _num(raw.get(name))
        if value is not None:
            return value
    return None


def _first_text(raw: dict[str, Any], names: list[str]) -> str | None:
    for name in names:
        value = raw.get(name)
        if value is not None and str(value).strip():
            return str(value).strip()
    return None


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _quarter_from_period(value: Any) -> int | None:
    if not value:
        return None
    text = str(value).upper().strip()
    if text.startswith("Q") and text[1:].isdigit():
        quarter = int(text[1:])
        if 1 <= quarter <= 4:
            return quarter
    return None


def _quarter_from_date(value: date | None) -> int | None:
    if value is None:
        return None
    return ((value.month - 1) // 3) + 1


def _safe_ratio(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator in (None, 0):
        return None
    return numerator / denominator


def _growth(current: float | None, previous: float | None) -> float | None:
    if current is None or previous in (None, 0):
        return None
    return (current - previous) / abs(previous)


def _profile_value(raw: dict[str, Any] | None, names: list[str]) -> str | None:
    if not raw:
        return None
    return _first_text(raw, names)


def _profile_number(raw: dict[str, Any] | None, names: list[str]) -> float | None:
    if not raw:
        return None
    return _first_number(raw, names)


def _normalize_statement(
    raw: dict[str, Any],
    statement_type: str,
    period: str,
    provider: str,
) -> dict[str, Any] | None:
    fiscal_date = _parse_date(raw.get("date") or raw.get("fiscalDateEnding"))
    fiscal_year_raw = raw.get("calendarYear") or raw.get("fiscalYear")
    fiscal_year = None
    if fiscal_year_raw:
        try:
            fiscal_year = int(str(fiscal_year_raw)[:4])
        except ValueError:
            fiscal_year = None
    if fiscal_year is None and fiscal_date:
        fiscal_year = fiscal_date.year
    if fiscal_year is None:
        return None

    fiscal_quarter = 0
    if period == "quarter":
        fiscal_quarter = _quarter_from_period(raw.get("period")) or _quarter_from_date(fiscal_date) or 0
    if period == "quarter" and fiscal_quarter == 0:
        return None

    record: dict[str, Any] = {
        "statement_type": statement_type,
        "period": period,
        "fiscal_year": fiscal_year,
        "fiscal_quarter": fiscal_quarter,
        "fiscal_date": fiscal_date,
        "provider": provider,
        "data": raw,
    }

    if statement_type == "income":
        record.update(
            {
                "revenue": _first_number(raw, ["revenue", "totalRevenue"]),
                "gross_profit": _first_number(raw, ["grossProfit"]),
                "operating_income": _first_number(raw, ["operatingIncome"]),
                "net_income": _first_number(raw, ["netIncome"]),
                "eps": _first_number(raw, ["eps", "epsdiluted", "reportedEPS"]),
            }
        )
    elif statement_type == "cash_flow":
        operating_cash_flow = _first_number(raw, ["operatingCashFlow", "operatingCashflow"])
        capex = _first_number(raw, ["capitalExpenditure", "capitalExpenditures"])
        free_cash_flow = _first_number(raw, ["freeCashFlow"])
        if free_cash_flow is None and operating_cash_flow is not None and capex is not None:
            free_cash_flow = operating_cash_flow + capex if capex < 0 else operating_cash_flow - capex
        record.update(
            {
                "operating_cash_flow": operating_cash_flow,
                "capital_expenditure": capex,
                "free_cash_flow": free_cash_flow,
            }
        )
    elif statement_type == "balance_sheet":
        record.update(
            {
                "total_assets": _first_number(raw, ["totalAssets"]),
                "total_liabilities": _first_number(raw, ["totalLiabilities"]),
                "total_debt": _first_number(raw, ["totalDebt", "shortLongTermDebtTotal"]),
                "cash_and_equivalents": _first_number(
                    raw,
                    ["cashAndCashEquivalents", "cashAndCashEquivalentsAtCarryingValue"],
                ),
                "current_assets": _first_number(raw, ["totalCurrentAssets", "currentAssets"]),
                "current_liabilities": _first_number(
                    raw, ["totalCurrentLiabilities", "currentLiabilities"]
                ),
            }
        )

    return record


def _metric_period_key(raw: dict[str, Any], period: str) -> tuple[str, int, int] | None:
    fiscal_date = _parse_date(raw.get("date") or raw.get("fiscalDateEnding") or raw.get("LatestQuarter"))
    fiscal_year_raw = raw.get("calendarYear") or raw.get("fiscalYear")
    fiscal_year = None
    if fiscal_year_raw:
        try:
            fiscal_year = int(str(fiscal_year_raw)[:4])
        except ValueError:
            fiscal_year = None
    if fiscal_year is None and fiscal_date:
        fiscal_year = fiscal_date.year
    if fiscal_year is None:
        return None

    fiscal_quarter = 0
    if period == "quarter":
        fiscal_quarter = _quarter_from_period(raw.get("period")) or _quarter_from_date(fiscal_date) or 0
    if period == "quarter" and fiscal_quarter == 0:
        return None
    return period, fiscal_year, fiscal_quarter


def _key_metric_values(raw: dict[str, Any]) -> dict[str, float | None]:
    return {
        "eps": _first_number(raw, ["netIncomePerShare", "EPS", "DilutedEPSTTM"]),
        "roe": _first_number(raw, ["roe", "returnOnEquity", "ReturnOnEquityTTM"]),
        "roa": _first_number(raw, ["returnOnAssets", "ReturnOnAssetsTTM"]),
        "current_ratio": _first_number(raw, ["currentRatio"]),
        "debt_to_equity": _first_number(raw, ["debtToEquity"]),
        "pe_ratio": _first_number(raw, ["peRatio", "PERatio", "TrailingPE"]),
        "price_to_sales": _first_number(
            raw, ["priceToSalesRatio", "priceToSalesRatioTTM", "PriceToSalesRatioTTM"]
        ),
        "price_to_book": _first_number(raw, ["pbRatio", "PriceToBookRatio"]),
        "market_cap": _first_number(raw, ["marketCap", "mktCap", "MarketCapitalization"]),
        "net_margin": _first_number(raw, ["netProfitMargin", "ProfitMargin"]),
        "operating_margin": _first_number(raw, ["operatingProfitMargin", "OperatingMarginTTM"]),
        "revenue_growth": _first_number(raw, ["revenueGrowth", "QuarterlyRevenueGrowthYOY"]),
        "net_income_growth": _first_number(raw, ["netIncomeGrowth", "QuarterlyEarningsGrowthYOY"]),
    }


def _merge_metric(target: dict[str, Any], values: dict[str, Any]) -> None:
    for key, value in values.items():
        if value is not None:
            target[key] = value


def _build_metric_records(
    provider: str,
    statements: list[dict[str, Any]],
    key_metrics: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    combined: dict[tuple[str, int, int], dict[str, Any]] = {}

    for statement in statements:
        key = (
            statement["period"],
            statement["fiscal_year"],
            statement["fiscal_quarter"],
        )
        metrics = combined.setdefault(
            key,
            {
                "period": statement["period"],
                "fiscal_year": statement["fiscal_year"],
                "fiscal_quarter": statement["fiscal_quarter"],
                "fiscal_date": statement["fiscal_date"],
                "provider": provider,
                "data": {},
            },
        )
        if statement["fiscal_date"] and not metrics.get("fiscal_date"):
            metrics["fiscal_date"] = statement["fiscal_date"]
        metrics["data"][statement["statement_type"]] = statement["data"]

        if statement["statement_type"] == "income":
            _merge_metric(
                metrics,
                {
                    "revenue": statement.get("revenue"),
                    "net_income": statement.get("net_income"),
                    "eps": statement.get("eps"),
                    "gross_margin": _safe_ratio(statement.get("gross_profit"), statement.get("revenue")),
                    "operating_margin": _safe_ratio(
                        statement.get("operating_income"), statement.get("revenue")
                    ),
                    "net_margin": _safe_ratio(statement.get("net_income"), statement.get("revenue")),
                },
            )
        elif statement["statement_type"] == "cash_flow":
            revenue = metrics.get("revenue")
            _merge_metric(
                metrics,
                {
                    "free_cash_flow": statement.get("free_cash_flow"),
                    "free_cash_flow_margin": _safe_ratio(statement.get("free_cash_flow"), revenue),
                },
            )
        elif statement["statement_type"] == "balance_sheet":
            equity = None
            total_assets = statement.get("total_assets")
            total_liabilities = statement.get("total_liabilities")
            if total_assets is not None and total_liabilities is not None:
                equity = total_assets - total_liabilities
            _merge_metric(
                metrics,
                {
                    "total_debt": statement.get("total_debt"),
                    "current_ratio": _safe_ratio(
                        statement.get("current_assets"), statement.get("current_liabilities")
                    ),
                    "debt_to_equity": _safe_ratio(statement.get("total_debt"), equity),
                    "roa": _safe_ratio(metrics.get("net_income"), total_assets),
                    "roe": _safe_ratio(metrics.get("net_income"), equity),
                },
            )

    for item_period, rows in key_metrics.items():
        for raw in rows:
            key = _metric_period_key(raw, item_period)
            if key is None:
                continue
            metrics = combined.setdefault(
                key,
                {
                    "period": key[0],
                    "fiscal_year": key[1],
                    "fiscal_quarter": key[2],
                    "fiscal_date": _parse_date(
                        raw.get("date") or raw.get("fiscalDateEnding") or raw.get("LatestQuarter")
                    ),
                    "provider": provider,
                    "data": {},
                },
            )
            metrics["data"]["key_metrics"] = raw
            _merge_metric(metrics, _key_metric_values(raw))

    records = list(combined.values())
    for item_period in {"annual", "quarter"}:
        period_records = [r for r in records if r["period"] == item_period]
        period_records.sort(
            key=lambda r: (
                r.get("fiscal_date") or date(r["fiscal_year"], 1, 1),
                r["fiscal_year"],
                r["fiscal_quarter"],
            )
        )
        previous: dict[str, Any] | None = None
        for record in period_records:
            if previous:
                record.setdefault("revenue_growth", _growth(record.get("revenue"), previous.get("revenue")))
                record.setdefault(
                    "net_income_growth",
                    _growth(record.get("net_income"), previous.get("net_income")),
                )
            previous = record

    return records


def _normalize_price(raw: dict[str, Any]) -> dict[str, Any] | None:
    price_date = _parse_date(raw.get("date"))
    if not price_date:
        return None
    return {
        "price_date": price_date,
        "open_price": _first_number(raw, ["open", "1. open"]),
        "high_price": _first_number(raw, ["high", "2. high"]),
        "low_price": _first_number(raw, ["low", "3. low"]),
        "close_price": _first_number(raw, ["close", "4. close", "5. adjusted close"]),
        "volume": _first_number(raw, ["volume", "6. volume"]),
    }


async def sync_company_financials(
    symbol: str,
    provider_name: str = "auto",
    period: str = "both",
    limit: int = 8,
    price_limit: int = 120,
) -> dict[str, Any]:
    symbol = symbol.strip().upper()
    provider = get_financial_provider(provider_name)  # raises ProviderError with a user-safe message
    payload = await provider.fetch_company_financials(symbol, period, limit, price_limit)

    profile = payload.profile or {}
    profile_name = _profile_value(profile, ["companyName", "Name", "name"])
    statements: list[dict[str, Any]] = []
    for item_period, rows in payload.income_statements.items():
        statements.extend(
            filter(
                None,
                (_normalize_statement(row, "income", item_period, payload.provider) for row in rows),
            )
        )
    for item_period, rows in payload.balance_sheets.items():
        statements.extend(
            filter(
                None,
                (_normalize_statement(row, "balance_sheet", item_period, payload.provider) for row in rows),
            )
        )
    for item_period, rows in payload.cash_flows.items():
        statements.extend(
            filter(
                None,
                (_normalize_statement(row, "cash_flow", item_period, payload.provider) for row in rows),
            )
        )

    metric_records = _build_metric_records(payload.provider, statements, payload.key_metrics)
    prices = [price for price in (_normalize_price(row) for row in payload.price_history) if price]

    data_gaps = list(payload.data_gaps)
    if not statements:
        data_gaps.append("No financial statements were normalized from the provider payload.")
    if not metric_records:
        data_gaps.append("No financial metrics were normalized from the provider payload.")

    statement_counts = {statement_type: 0 for statement_type in STATEMENT_TYPES}

    async with get_connection() as conn:
        async with conn.transaction():
            company_row = await conn.fetchrow(
                """
                INSERT INTO companies (
                    symbol, name, exchange, sector, industry, country, currency,
                    website, description, market_cap, provider, profile_json, updated_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12::jsonb, now())
                ON CONFLICT (symbol) DO UPDATE SET
                    name = COALESCE(EXCLUDED.name, companies.name),
                    exchange = COALESCE(EXCLUDED.exchange, companies.exchange),
                    sector = COALESCE(EXCLUDED.sector, companies.sector),
                    industry = COALESCE(EXCLUDED.industry, companies.industry),
                    country = COALESCE(EXCLUDED.country, companies.country),
                    currency = COALESCE(EXCLUDED.currency, companies.currency),
                    website = COALESCE(EXCLUDED.website, companies.website),
                    description = COALESCE(EXCLUDED.description, companies.description),
                    market_cap = COALESCE(EXCLUDED.market_cap, companies.market_cap),
                    provider = EXCLUDED.provider,
                    profile_json = COALESCE(EXCLUDED.profile_json, companies.profile_json),
                    updated_at = now()
                RETURNING id
                """,
                symbol,
                profile_name,
                _profile_value(profile, ["exchangeShortName", "Exchange", "exchange"]),
                _profile_value(profile, ["sector", "Sector"]),
                _profile_value(profile, ["industry", "Industry"]),
                _profile_value(profile, ["country", "Country"]),
                _profile_value(profile, ["currency", "Currency"]),
                _profile_value(profile, ["website", "Website"]),
                _profile_value(profile, ["description", "Description"]),
                _profile_number(profile, ["mktCap", "MarketCapitalization", "marketCap"]),
                payload.provider,
                json.dumps(profile) if profile else None,
            )
            company_id = company_row["id"]

            for statement in statements:
                await conn.execute(
                    """
                    INSERT INTO financial_statements (
                        company_id, statement_type, period, fiscal_year, fiscal_quarter, fiscal_date,
                        revenue, gross_profit, operating_income, net_income, eps,
                        operating_cash_flow, capital_expenditure, free_cash_flow,
                        total_assets, total_liabilities, total_debt, cash_and_equivalents,
                        current_assets, current_liabilities, data, provider, updated_at
                    )
                    VALUES (
                        $1, $2, $3, $4, $5, $6,
                        $7, $8, $9, $10, $11,
                        $12, $13, $14,
                        $15, $16, $17, $18,
                        $19, $20, $21::jsonb, $22, now()
                    )
                    ON CONFLICT (company_id, statement_type, period, fiscal_year, fiscal_quarter)
                    DO UPDATE SET
                        fiscal_date = EXCLUDED.fiscal_date,
                        revenue = EXCLUDED.revenue,
                        gross_profit = EXCLUDED.gross_profit,
                        operating_income = EXCLUDED.operating_income,
                        net_income = EXCLUDED.net_income,
                        eps = EXCLUDED.eps,
                        operating_cash_flow = EXCLUDED.operating_cash_flow,
                        capital_expenditure = EXCLUDED.capital_expenditure,
                        free_cash_flow = EXCLUDED.free_cash_flow,
                        total_assets = EXCLUDED.total_assets,
                        total_liabilities = EXCLUDED.total_liabilities,
                        total_debt = EXCLUDED.total_debt,
                        cash_and_equivalents = EXCLUDED.cash_and_equivalents,
                        current_assets = EXCLUDED.current_assets,
                        current_liabilities = EXCLUDED.current_liabilities,
                        data = EXCLUDED.data,
                        provider = EXCLUDED.provider,
                        updated_at = now()
                    """,
                    company_id,
                    statement["statement_type"],
                    statement["period"],
                    statement["fiscal_year"],
                    statement["fiscal_quarter"],
                    statement["fiscal_date"],
                    statement.get("revenue"),
                    statement.get("gross_profit"),
                    statement.get("operating_income"),
                    statement.get("net_income"),
                    statement.get("eps"),
                    statement.get("operating_cash_flow"),
                    statement.get("capital_expenditure"),
                    statement.get("free_cash_flow"),
                    statement.get("total_assets"),
                    statement.get("total_liabilities"),
                    statement.get("total_debt"),
                    statement.get("cash_and_equivalents"),
                    statement.get("current_assets"),
                    statement.get("current_liabilities"),
                    json.dumps(statement["data"]),
                    payload.provider,
                )
                statement_counts[statement["statement_type"]] += 1

            for metric in metric_records:
                await conn.execute(
                    """
                    INSERT INTO financial_metrics (
                        company_id, period, fiscal_year, fiscal_quarter, fiscal_date,
                        revenue, revenue_growth, net_income, net_income_growth, eps,
                        free_cash_flow, free_cash_flow_margin, gross_margin, operating_margin,
                        net_margin, roe, roa, total_debt, current_ratio, debt_to_equity,
                        pe_ratio, price_to_sales, price_to_book, market_cap,
                        data, provider, updated_at
                    )
                    VALUES (
                        $1, $2, $3, $4, $5,
                        $6, $7, $8, $9, $10,
                        $11, $12, $13, $14,
                        $15, $16, $17, $18, $19, $20,
                        $21, $22, $23, $24,
                        $25::jsonb, $26, now()
                    )
                    ON CONFLICT (company_id, period, fiscal_year, fiscal_quarter)
                    DO UPDATE SET
                        fiscal_date = EXCLUDED.fiscal_date,
                        revenue = EXCLUDED.revenue,
                        revenue_growth = EXCLUDED.revenue_growth,
                        net_income = EXCLUDED.net_income,
                        net_income_growth = EXCLUDED.net_income_growth,
                        eps = EXCLUDED.eps,
                        free_cash_flow = EXCLUDED.free_cash_flow,
                        free_cash_flow_margin = EXCLUDED.free_cash_flow_margin,
                        gross_margin = EXCLUDED.gross_margin,
                        operating_margin = EXCLUDED.operating_margin,
                        net_margin = EXCLUDED.net_margin,
                        roe = EXCLUDED.roe,
                        roa = EXCLUDED.roa,
                        total_debt = EXCLUDED.total_debt,
                        current_ratio = EXCLUDED.current_ratio,
                        debt_to_equity = EXCLUDED.debt_to_equity,
                        pe_ratio = EXCLUDED.pe_ratio,
                        price_to_sales = EXCLUDED.price_to_sales,
                        price_to_book = EXCLUDED.price_to_book,
                        market_cap = EXCLUDED.market_cap,
                        data = EXCLUDED.data,
                        provider = EXCLUDED.provider,
                        updated_at = now()
                    """,
                    company_id,
                    metric["period"],
                    metric["fiscal_year"],
                    metric["fiscal_quarter"],
                    metric.get("fiscal_date"),
                    metric.get("revenue"),
                    metric.get("revenue_growth"),
                    metric.get("net_income"),
                    metric.get("net_income_growth"),
                    metric.get("eps"),
                    metric.get("free_cash_flow"),
                    metric.get("free_cash_flow_margin"),
                    metric.get("gross_margin"),
                    metric.get("operating_margin"),
                    metric.get("net_margin"),
                    metric.get("roe"),
                    metric.get("roa"),
                    metric.get("total_debt"),
                    metric.get("current_ratio"),
                    metric.get("debt_to_equity"),
                    metric.get("pe_ratio"),
                    metric.get("price_to_sales"),
                    metric.get("price_to_book"),
                    metric.get("market_cap"),
                    json.dumps(metric.get("data") or {}),
                    payload.provider,
                )

            for price in prices:
                await conn.execute(
                    """
                    INSERT INTO price_history (
                        company_id, price_date, open_price, high_price, low_price,
                        close_price, volume, provider, updated_at
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, now())
                    ON CONFLICT (company_id, price_date) DO UPDATE SET
                        open_price = EXCLUDED.open_price,
                        high_price = EXCLUDED.high_price,
                        low_price = EXCLUDED.low_price,
                        close_price = EXCLUDED.close_price,
                        volume = EXCLUDED.volume,
                        provider = EXCLUDED.provider,
                        updated_at = now()
                    """,
                    company_id,
                    price["price_date"],
                    price.get("open_price"),
                    price.get("high_price"),
                    price.get("low_price"),
                    price.get("close_price"),
                    price.get("volume"),
                    payload.provider,
                )

    return {
        "symbol": symbol,
        "provider": payload.provider,
        "profile_synced": bool(payload.profile),
        "statements_synced": statement_counts,
        "metrics_synced": len(metric_records),
        "prices_synced": len(prices),
        "data_gaps": data_gaps,
    }
