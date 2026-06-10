"""
Provider abstraction for company fundamentals and market data.
Routes call services, services call this module, and provider-specific HTTP
details stay here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

import httpx

from ..config import get_settings

SyncPeriod = Literal["annual", "quarter", "both"]
ProviderName = Literal["auto", "fmp", "alpha_vantage"]


class ProviderError(Exception):
    pass


@dataclass
class FinancialProviderPayload:
    provider: str
    profile: dict[str, Any] | None = None
    income_statements: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    balance_sheets: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    cash_flows: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    key_metrics: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    price_history: list[dict[str, Any]] = field(default_factory=list)
    data_gaps: list[str] = field(default_factory=list)


class FinancialDataProvider(Protocol):
    name: str

    async def fetch_company_financials(
        self,
        symbol: str,
        period: SyncPeriod,
        limit: int,
        price_limit: int,
    ) -> FinancialProviderPayload:
        ...


def _periods(period: SyncPeriod) -> list[Literal["annual", "quarter"]]:
    if period == "both":
        return ["annual", "quarter"]
    return [period]


def _require_json_success(provider: str, data: Any) -> None:
    if isinstance(data, dict):
        message = (
            data.get("Error Message")
            or data.get("Information")
            or data.get("Note")
            or data.get("error")
        )
        if message:
            raise ProviderError(f"{provider} API message: {message}")


class FMPFinancialDataProvider:
    name = "fmp"
    base_url = "https://financialmodelingprep.com/stable"

    def __init__(self, api_key: str):
        if not api_key:
            raise ProviderError(
                "FMP_API_KEY is not set. Set it in .env or use provider='alpha_vantage'."
            )
        self.api_key = api_key

    async def _get(self, client: httpx.AsyncClient, path: str, params: dict[str, Any]) -> Any:
        request_params = {**params, "apikey": self.api_key}
        try:
            response = await client.get(f"{self.base_url}{path}", params=request_params)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:200].strip()
            suffix = f": {detail}" if detail else ""
            raise ProviderError(
                f"FMP HTTP error {exc.response.status_code} for {path}{suffix}"
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderError(f"FMP request failed for {path}: {exc}") from exc

        data = response.json()
        _require_json_success("FMP", data)
        return data

    async def fetch_company_financials(
        self,
        symbol: str,
        period: SyncPeriod,
        limit: int,
        price_limit: int,
    ) -> FinancialProviderPayload:
        payload = FinancialProviderPayload(provider=self.name)

        async with httpx.AsyncClient(timeout=30) as client:
            profile = await self._get(client, "/profile", {"symbol": symbol})
            if isinstance(profile, list) and profile:
                payload.profile = profile[0]
            elif isinstance(profile, dict) and profile:
                payload.profile = profile
            else:
                payload.data_gaps.append(f"FMP returned no company profile for {symbol}.")

            for item_period in _periods(period):
                params = {"symbol": symbol, "period": item_period, "limit": limit}
                try:
                    income = await self._get(client, "/income-statement", params)
                    balance = await self._get(client, "/balance-sheet-statement", params)
                    cash = await self._get(client, "/cash-flow-statement", params)
                except ProviderError as exc:
                    if "limit" not in str(exc).lower() or limit <= 5:
                        raise
                    retry_params = {**params, "limit": 5}
                    payload.data_gaps.append(
                        f"FMP plan rejected limit={limit} for {item_period}; retried with limit=5."
                    )
                    income = await self._get(client, "/income-statement", retry_params)
                    balance = await self._get(client, "/balance-sheet-statement", retry_params)
                    cash = await self._get(client, "/cash-flow-statement", retry_params)
                try:
                    metrics = await self._get(client, "/key-metrics", params)
                except ProviderError as exc:
                    metrics = []
                    payload.data_gaps.append(
                        f"FMP key metrics unavailable for {item_period}: {exc}"
                    )

                payload.income_statements[item_period] = income if isinstance(income, list) else []
                payload.balance_sheets[item_period] = balance if isinstance(balance, list) else []
                payload.cash_flows[item_period] = cash if isinstance(cash, list) else []
                payload.key_metrics[item_period] = metrics if isinstance(metrics, list) else []

                if not payload.income_statements[item_period]:
                    payload.data_gaps.append(f"No {item_period} income statements returned by FMP.")
                if not payload.balance_sheets[item_period]:
                    payload.data_gaps.append(f"No {item_period} balance sheets returned by FMP.")
                if not payload.cash_flows[item_period]:
                    payload.data_gaps.append(f"No {item_period} cash-flow statements returned by FMP.")
                if not payload.key_metrics[item_period]:
                    payload.data_gaps.append(f"No {item_period} key metrics returned by FMP.")

            prices = await self._get(
                client,
                "/historical-price-eod/full",
                {"symbol": symbol},
            )
            if isinstance(prices, dict):
                payload.price_history = (prices.get("historical") or [])[:price_limit]
            elif isinstance(prices, list):
                payload.price_history = prices[:price_limit]
            if not payload.price_history:
                payload.data_gaps.append(f"No price history returned by FMP for {symbol}.")

        return payload


class AlphaVantageFinancialDataProvider:
    name = "alpha_vantage"
    base_url = "https://www.alphavantage.co/query"

    def __init__(self, api_key: str):
        if not api_key:
            raise ProviderError(
                "ALPHA_VANTAGE_API_KEY is not set. Set it in .env or use provider='fmp'."
            )
        self.api_key = api_key

    async def _get(self, client: httpx.AsyncClient, params: dict[str, Any]) -> Any:
        request_params = {**params, "apikey": self.api_key}
        try:
            response = await client.get(self.base_url, params=request_params)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            function = params.get("function", "unknown")
            raise ProviderError(
                f"Alpha Vantage HTTP error {exc.response.status_code} for {function}"
            ) from exc
        except httpx.RequestError as exc:
            function = params.get("function", "unknown")
            raise ProviderError(f"Alpha Vantage request failed for {function}: {exc}") from exc

        data = response.json()
        _require_json_success("Alpha Vantage", data)
        return data

    async def fetch_company_financials(
        self,
        symbol: str,
        period: SyncPeriod,
        limit: int,
        price_limit: int,
    ) -> FinancialProviderPayload:
        payload = FinancialProviderPayload(provider=self.name)
        wanted_periods = _periods(period)

        async with httpx.AsyncClient(timeout=30) as client:
            overview = await self._get(
                client, {"function": "OVERVIEW", "symbol": symbol}
            )
            payload.profile = overview if isinstance(overview, dict) and overview else None
            if not payload.profile:
                payload.data_gaps.append(f"Alpha Vantage returned no company overview for {symbol}.")

            income = await self._get(
                client, {"function": "INCOME_STATEMENT", "symbol": symbol}
            )
            balance = await self._get(
                client, {"function": "BALANCE_SHEET", "symbol": symbol}
            )
            cash = await self._get(
                client, {"function": "CASH_FLOW", "symbol": symbol}
            )

            if "annual" in wanted_periods:
                payload.income_statements["annual"] = (income.get("annualReports") or [])[:limit]
                payload.balance_sheets["annual"] = (balance.get("annualReports") or [])[:limit]
                payload.cash_flows["annual"] = (cash.get("annualReports") or [])[:limit]
            if "quarter" in wanted_periods:
                payload.income_statements["quarter"] = (income.get("quarterlyReports") or [])[:limit]
                payload.balance_sheets["quarter"] = (balance.get("quarterlyReports") or [])[:limit]
                payload.cash_flows["quarter"] = (cash.get("quarterlyReports") or [])[:limit]

            if payload.profile:
                # Alpha Vantage exposes many valuation/profitability metrics in OVERVIEW.
                for item_period in wanted_periods:
                    payload.key_metrics[item_period] = [payload.profile]
            else:
                for item_period in wanted_periods:
                    payload.key_metrics[item_period] = []

            for item_period in wanted_periods:
                if not payload.income_statements.get(item_period):
                    payload.data_gaps.append(
                        f"No {item_period} income statements returned by Alpha Vantage."
                    )
                if not payload.balance_sheets.get(item_period):
                    payload.data_gaps.append(
                        f"No {item_period} balance sheets returned by Alpha Vantage."
                    )
                if not payload.cash_flows.get(item_period):
                    payload.data_gaps.append(
                        f"No {item_period} cash-flow statements returned by Alpha Vantage."
                    )

            prices = await self._get(
                client,
                {
                    "function": "TIME_SERIES_DAILY_ADJUSTED",
                    "symbol": symbol,
                    "outputsize": "compact",
                },
            )
            series = prices.get("Time Series (Daily)") if isinstance(prices, dict) else None
            if isinstance(series, dict):
                for price_date, values in list(series.items())[:price_limit]:
                    payload.price_history.append({"date": price_date, **values})
            if not payload.price_history:
                payload.data_gaps.append(
                    f"No daily adjusted price history returned by Alpha Vantage for {symbol}."
                )

        return payload


def get_financial_provider(provider: ProviderName = "auto") -> FinancialDataProvider:
    settings = get_settings()

    if provider == "auto":
        if settings.fmp_api_key:
            return FMPFinancialDataProvider(settings.fmp_api_key)
        if settings.alpha_vantage_api_key:
            return AlphaVantageFinancialDataProvider(settings.alpha_vantage_api_key)
        raise ProviderError(
            "No financial data provider API key is set. "
            "Set FMP_API_KEY or ALPHA_VANTAGE_API_KEY in .env."
        )

    if provider == "fmp":
        return FMPFinancialDataProvider(settings.fmp_api_key)
    if provider == "alpha_vantage":
        return AlphaVantageFinancialDataProvider(settings.alpha_vantage_api_key)

    raise ProviderError(f"Unsupported financial data provider: {provider}")
