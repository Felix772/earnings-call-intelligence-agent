import logging
from typing import Optional

from fastapi import APIRouter, Body, HTTPException

from ..schemas import RecommendationRequest, RecommendationResponse
from ..services.recommendations import generate_recommendation

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.post("/{ticker}", response_model=RecommendationResponse)
async def recommendation(
    ticker: str,
    req: Optional[RecommendationRequest] = Body(default=None),
) -> RecommendationResponse:
    payload = req or RecommendationRequest()
    try:
        return await generate_recommendation(
            symbol=ticker,
            period=payload.period,
            limit=payload.limit,
            config=payload.custom_config,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
