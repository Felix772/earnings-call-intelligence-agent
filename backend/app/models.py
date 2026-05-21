"""
Pure data classes mirroring DB rows. No ORM — we use raw asyncpg.
These are used internally; Pydantic schemas handle API boundaries.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from uuid import UUID


@dataclass
class Company:
    id: UUID
    symbol: str
    name: Optional[str]
    created_at: datetime


@dataclass
class Transcript:
    id: UUID
    company_id: UUID
    fiscal_year: int
    fiscal_quarter: int
    source: str
    raw_text: str
    created_at: datetime


@dataclass
class TranscriptChunk:
    id: UUID
    transcript_id: UUID
    section: Optional[str]
    speaker: Optional[str]
    chunk_index: int
    content: str
    token_estimate: Optional[int]
    embedding: Optional[list]
    created_at: datetime


@dataclass
class Report:
    id: UUID
    company_id: UUID
    current_transcript_id: UUID
    prior_transcript_id: Optional[UUID]
    report_type: str
    report_json: dict
    created_at: datetime
