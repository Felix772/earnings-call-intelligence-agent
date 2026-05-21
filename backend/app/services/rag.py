"""
RAG retrieval: embed query, find similar chunks via pgvector cosine similarity.
"""
import json
import logging
from dataclasses import dataclass
from uuid import UUID

from ..db import get_connection
from .embeddings import embed_texts

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    chunk_id: UUID
    transcript_id: UUID
    fiscal_year: int
    fiscal_quarter: int
    symbol: str
    speaker: str | None
    content: str
    similarity: float


async def retrieve_chunks(
    symbol: str,
    question: str,
    top_k: int = 8,
) -> list[RetrievedChunk]:
    """
    Embed the question and return the top-k most similar chunks for the ticker.
    """
    embeddings = await embed_texts([question])
    query_vec = embeddings[0]
    query_vec_str = json.dumps(query_vec)

    async with get_connection() as conn:
        rows = await conn.fetch(
            """
            SELECT
                tc.id           AS chunk_id,
                tc.transcript_id,
                t.fiscal_year,
                t.fiscal_quarter,
                c.symbol,
                tc.speaker,
                tc.content,
                1 - (tc.embedding <=> $1::vector) AS similarity
            FROM transcript_chunks tc
            JOIN transcripts t  ON t.id  = tc.transcript_id
            JOIN companies   c  ON c.id  = t.company_id
            WHERE c.symbol = $2
              AND tc.embedding IS NOT NULL
            ORDER BY tc.embedding <=> $1::vector
            LIMIT $3
            """,
            query_vec_str,
            symbol,
            top_k,
        )

    return [
        RetrievedChunk(
            chunk_id=row["chunk_id"],
            transcript_id=row["transcript_id"],
            fiscal_year=row["fiscal_year"],
            fiscal_quarter=row["fiscal_quarter"],
            symbol=row["symbol"],
            speaker=row["speaker"],
            content=row["content"],
            similarity=float(row["similarity"]),
        )
        for row in rows
    ]
