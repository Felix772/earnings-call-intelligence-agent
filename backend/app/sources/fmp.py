"""
Financial Modeling Prep (FMP) earnings call transcript source.
Docs: https://site.financialmodelingprep.com/developer/docs/earning-call-transcript-api
"""
import httpx

from ..config import get_settings


class ProviderError(Exception):
    pass


async def fetch_earnings_call_transcript(
    symbol: str,
    fiscal_year: int,
    fiscal_quarter: int,
) -> str:
    """
    Fetch an earnings call transcript from Financial Modeling Prep.
    Returns the full transcript text.
    Raises ProviderError on missing key, HTTP error, or unexpected response.
    """
    settings = get_settings()
    api_key = settings.fmp_api_key
    if not api_key:
        raise ProviderError(
            "FMP_API_KEY is not set. "
            "Set it in your .env file or use /ingest/local for local transcripts."
        )

    url = f"https://financialmodelingprep.com/api/v3/earning_call_transcript/{symbol}"
    params = {
        "year": fiscal_year,
        "quarter": fiscal_quarter,
        "apikey": api_key,
    }

    async with httpx.AsyncClient(timeout=30) as client:
        try:
            response = await client.get(url, params=params)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise ProviderError(
                f"FMP HTTP error {exc.response.status_code} for {symbol} {fiscal_year}Q{fiscal_quarter}"
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderError(f"FMP request failed: {exc}") from exc

    data = response.json()

    # FMP returns a list of transcript objects
    if not isinstance(data, list) or len(data) == 0:
        raise ProviderError(
            f"FMP returned no transcript for {symbol} {fiscal_year}Q{fiscal_quarter}. "
            f"Verify the symbol and quarter are correct and your API plan includes transcript access."
        )

    # Each item: {"symbol": ..., "quarter": ..., "year": ..., "date": ..., "content": "..."}
    entry = data[0]
    content = entry.get("content", "").strip()
    if not content:
        raise ProviderError(
            f"FMP transcript for {symbol} {fiscal_year}Q{fiscal_quarter} has empty content."
        )

    return content
