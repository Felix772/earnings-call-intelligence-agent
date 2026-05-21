"""
Alpha Vantage earnings call transcript source.
Docs: https://www.alphavantage.co/documentation/#earnings-call-transcript
"""
import httpx

from ..config import get_settings


class ProviderError(Exception):
    pass


def _quarter_label(fiscal_year: int, fiscal_quarter: int) -> str:
    """Convert year/quarter to Alpha Vantage format: 2024Q1."""
    return f"{fiscal_year}Q{fiscal_quarter}"


async def fetch_earnings_call_transcript(
    symbol: str,
    fiscal_year: int,
    fiscal_quarter: int,
) -> str:
    """
    Fetch an earnings call transcript from Alpha Vantage.
    Returns the full transcript text.
    Raises ProviderError on missing key, HTTP error, or unexpected response.
    """
    settings = get_settings()
    api_key = settings.alpha_vantage_api_key
    if not api_key:
        raise ProviderError(
            "ALPHA_VANTAGE_API_KEY is not set. "
            "Set it in your .env file or use /ingest/local for local transcripts."
        )

    quarter = _quarter_label(fiscal_year, fiscal_quarter)
    url = "https://www.alphavantage.co/query"
    params = {
        "function": "EARNINGS_CALL_TRANSCRIPT",
        "symbol": symbol,
        "quarter": quarter,
        "apikey": api_key,
    }

    async with httpx.AsyncClient(timeout=30) as client:
        try:
            response = await client.get(url, params=params)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise ProviderError(
                f"Alpha Vantage HTTP error {exc.response.status_code} for {symbol} {quarter}"
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderError(f"Alpha Vantage request failed: {exc}") from exc

    data = response.json()

    if "Information" in data:
        raise ProviderError(f"Alpha Vantage API message: {data['Information']}")

    if "Error Message" in data:
        raise ProviderError(f"Alpha Vantage error: {data['Error Message']}")

    # Expected: {"symbol": "...", "quarter": "...", "transcript": [...]}
    transcript_entries = data.get("transcript")
    if not transcript_entries or not isinstance(transcript_entries, list):
        raise ProviderError(
            f"Alpha Vantage returned no transcript data for {symbol} {quarter}. "
            f"Response keys: {list(data.keys())}"
        )

    # Each entry: {"speaker": "...", "title": "...", "content": "..."}
    lines = []
    for entry in transcript_entries:
        speaker = entry.get("speaker", "")
        content = entry.get("content", "").strip()
        if content:
            prefix = f"{speaker}: " if speaker else ""
            lines.append(f"{prefix}{content}")

    if not lines:
        raise ProviderError(f"Alpha Vantage transcript for {symbol} {quarter} contained no text.")

    return "\n\n".join(lines)
