import logging

from fastapi import APIRouter, HTTPException

from ..schemas import IngestLocalRequest, IngestProviderRequest, IngestResponse
from ..services.ingestion import ingest_transcript
from ..sources import alpha_vantage, fmp
from ..sources.alpha_vantage import ProviderError as AVError
from ..sources.fmp import ProviderError as FMPError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("/local", response_model=IngestResponse)
async def ingest_local(req: IngestLocalRequest) -> IngestResponse:
    transcript_id, chunk_count = await ingest_transcript(
        symbol=req.symbol,
        company_name=req.company_name,
        fiscal_year=req.fiscal_year,
        fiscal_quarter=req.fiscal_quarter,
        source=req.source,
        transcript_text=req.transcript_text,
    )
    return IngestResponse(
        transcript_id=transcript_id,
        symbol=req.symbol,
        fiscal_year=req.fiscal_year,
        fiscal_quarter=req.fiscal_quarter,
        chunk_count=chunk_count,
    )


@router.post("/alpha-vantage", response_model=IngestResponse)
async def ingest_alpha_vantage(req: IngestProviderRequest) -> IngestResponse:
    try:
        transcript_text = await alpha_vantage.fetch_earnings_call_transcript(
            symbol=req.symbol,
            fiscal_year=req.fiscal_year,
            fiscal_quarter=req.fiscal_quarter,
        )
    except AVError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    transcript_id, chunk_count = await ingest_transcript(
        symbol=req.symbol,
        company_name=None,
        fiscal_year=req.fiscal_year,
        fiscal_quarter=req.fiscal_quarter,
        source="alpha_vantage",
        transcript_text=transcript_text,
    )
    return IngestResponse(
        transcript_id=transcript_id,
        symbol=req.symbol,
        fiscal_year=req.fiscal_year,
        fiscal_quarter=req.fiscal_quarter,
        chunk_count=chunk_count,
    )


@router.post("/fmp", response_model=IngestResponse)
async def ingest_fmp(req: IngestProviderRequest) -> IngestResponse:
    try:
        transcript_text = await fmp.fetch_earnings_call_transcript(
            symbol=req.symbol,
            fiscal_year=req.fiscal_year,
            fiscal_quarter=req.fiscal_quarter,
        )
    except FMPError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    transcript_id, chunk_count = await ingest_transcript(
        symbol=req.symbol,
        company_name=None,
        fiscal_year=req.fiscal_year,
        fiscal_quarter=req.fiscal_quarter,
        source="fmp",
        transcript_text=transcript_text,
    )
    return IngestResponse(
        transcript_id=transcript_id,
        symbol=req.symbol,
        fiscal_year=req.fiscal_year,
        fiscal_quarter=req.fiscal_quarter,
        chunk_count=chunk_count,
    )
