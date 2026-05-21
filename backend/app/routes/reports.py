import logging

from fastapi import APIRouter, HTTPException

from ..schemas import ReportChangeRequest, ReportChangeResponse
from ..services.reporting import generate_change_report

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("/change", response_model=ReportChangeResponse)
async def change_report(req: ReportChangeRequest) -> ReportChangeResponse:
    try:
        result = await generate_change_report(
            symbol=req.symbol,
            fiscal_year=req.fiscal_year,
            fiscal_quarter=req.fiscal_quarter,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return ReportChangeResponse(
        report_id=result["report_id"],
        symbol=result["symbol"],
        fiscal_year=result["fiscal_year"],
        fiscal_quarter=result["fiscal_quarter"],
        prior_fiscal_year=result["prior_fiscal_year"],
        prior_fiscal_quarter=result["prior_fiscal_quarter"],
        report=result["report"],
    )
