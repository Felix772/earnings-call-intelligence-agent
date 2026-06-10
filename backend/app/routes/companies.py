import logging
from typing import Optional

from fastapi import APIRouter, Body, HTTPException, Query

from ..schemas import CompanySyncRequest, CompanySyncResponse, ImportantDataResponse
from ..services.financial_data import get_important_data
from ..services.financial_sync import sync_company_financials
from ..sources.financial_data import ProviderError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/companies", tags=["companies"])


@router.post("/{ticker}/sync", response_model=CompanySyncResponse)
async def sync_company(
    ticker: str,
    req: Optional[CompanySyncRequest] = Body(default=None),
) -> CompanySyncResponse:
    payload = req or CompanySyncRequest()
    symbol = ticker.strip().upper()
    try:
        result = await sync_company_financials(
            symbol=symbol,
            provider_name=payload.provider,
            period=payload.period,
            limit=payload.limit,
            price_limit=payload.price_limit,
        )
    except ProviderError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return CompanySyncResponse(**result)


@router.get("/{ticker}/important-data", response_model=ImportantDataResponse)
async def important_data(
    ticker: str,
    period: str = Query(default="quarter", pattern="^(annual|quarter)$"),
    fiscal_year: int | None = Query(default=None, ge=1990, le=2100),
    fiscal_quarter: int | None = Query(default=None, ge=1, le=4),
    limit: int = Query(default=8, ge=1, le=40),
) -> ImportantDataResponse:
    if period == "annual" and fiscal_quarter is not None:
        raise HTTPException(
            status_code=422,
            detail="fiscal_quarter can only be used when period='quarter'.",
        )

    try:
        return await get_important_data(
            symbol=ticker,
            period=period,
            fiscal_year=fiscal_year,
            fiscal_quarter=fiscal_quarter,
            limit=limit,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
