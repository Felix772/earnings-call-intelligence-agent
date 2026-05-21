"""
Core ingestion pipeline: upsert company + transcript, chunk, embed, store.
"""
import json
import logging
from uuid import UUID

from ..db import get_connection
from .chunking import chunk_transcript
from .embeddings import embed_texts

logger = logging.getLogger(__name__)


async def ingest_transcript(
    symbol: str,
    company_name: str | None,
    fiscal_year: int,
    fiscal_quarter: int,
    source: str,
    transcript_text: str,
) -> tuple[UUID, int]:
    """
    Full ingestion pipeline.
    Returns (transcript_id, chunk_count).
    """
    async with get_connection() as conn:
        # Upsert company
        company_row = await conn.fetchrow(
            """
            INSERT INTO companies (symbol, name)
            VALUES ($1, $2)
            ON CONFLICT (symbol) DO UPDATE
              SET name = COALESCE(EXCLUDED.name, companies.name)
            RETURNING id
            """,
            symbol,
            company_name,
        )
        company_id: UUID = company_row["id"]

        # Upsert transcript
        transcript_row = await conn.fetchrow(
            """
            INSERT INTO transcripts (company_id, fiscal_year, fiscal_quarter, source, raw_text)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (company_id, fiscal_year, fiscal_quarter) DO UPDATE
              SET source   = EXCLUDED.source,
                  raw_text = EXCLUDED.raw_text
            RETURNING id
            """,
            company_id,
            fiscal_year,
            fiscal_quarter,
            source,
            transcript_text,
        )
        transcript_id: UUID = transcript_row["id"]

        # Delete stale chunks
        await conn.execute(
            "DELETE FROM transcript_chunks WHERE transcript_id = $1",
            transcript_id,
        )

        # Chunk
        chunks = chunk_transcript(transcript_text)
        if not chunks:
            logger.warning("No chunks produced for %s %dQ%d", symbol, fiscal_year, fiscal_quarter)
            return transcript_id, 0

        # Embed
        texts = [c.content for c in chunks]
        embeddings = await embed_texts(texts)

        # Store chunks
        records = [
            (
                transcript_id,
                chunk.section,
                chunk.speaker,
                chunk.chunk_index,
                chunk.content,
                chunk.token_estimate,
                json.dumps(embeddings[i]),  # store as JSON string for asyncpg vector cast
            )
            for i, chunk in enumerate(chunks)
        ]

        await conn.executemany(
            """
            INSERT INTO transcript_chunks
              (transcript_id, section, speaker, chunk_index, content, token_estimate, embedding)
            VALUES ($1, $2, $3, $4, $5, $6, $7::vector)
            """,
            records,
        )

        logger.info(
            "Ingested %s %dQ%d: %d chunks",
            symbol,
            fiscal_year,
            fiscal_quarter,
            len(chunks),
        )
        return transcript_id, len(chunks)
