import logging

from fastapi import APIRouter, HTTPException

from ..schemas import AskRequest, AskResponse, Citation
from ..services.llm import generate_text
from ..services.rag import retrieve_chunks

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ask", tags=["ask"])

SYSTEM_PROMPT = """You are a cautious financial research assistant.
Answer the analyst's question using ONLY the transcript excerpts provided below.
You MUST:
- Cite sources inline using the exact tags supplied (e.g. [C1], [C2]).
- Acknowledge uncertainty with phrases like "the transcript does not clearly indicate..." when evidence is thin.
- NEVER make buy, sell, or hold recommendations.
- NEVER speculate beyond what the transcripts say.
- Keep your answer factual and evidence-grounded.
"""


@router.post("", response_model=AskResponse)
async def ask(req: AskRequest) -> AskResponse:
    try:
        chunks = await retrieve_chunks(
            symbol=req.symbol,
            question=req.question,
            top_k=req.top_k,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if not chunks:
        raise HTTPException(
            status_code=404,
            detail=f"No transcript data found for symbol {req.symbol!r}. Please ingest transcripts first.",
        )

    # Build context block with citation ids
    context_lines = []
    citations: list[Citation] = []
    for i, chunk in enumerate(chunks):
        cid = f"C{i + 1}"
        label = f"[{cid}] ({chunk.symbol} {chunk.fiscal_year}Q{chunk.fiscal_quarter})"
        if chunk.speaker:
            label += f" {chunk.speaker}:"
        context_lines.append(f"{label}\n{chunk.content}")
        citations.append(
            Citation(
                id=cid,
                symbol=chunk.symbol,
                fiscal_year=chunk.fiscal_year,
                fiscal_quarter=chunk.fiscal_quarter,
                speaker=chunk.speaker,
                content=chunk.content,
            )
        )

    context_block = "\n\n---\n\n".join(context_lines)
    user_prompt = f"TRANSCRIPT EXCERPTS:\n\n{context_block}\n\nQUESTION: {req.question}"

    try:
        answer = await generate_text(SYSTEM_PROMPT, user_prompt)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return AskResponse(answer=answer, citations=citations)
