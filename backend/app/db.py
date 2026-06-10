import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import asyncpg

from .config import get_settings

logger = logging.getLogger(__name__)

_pool: asyncpg.Pool | None = None

DDL = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS companies (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    symbol         TEXT UNIQUE NOT NULL,
    name           TEXT,
    exchange       TEXT,
    sector         TEXT,
    industry       TEXT,
    country        TEXT,
    currency       TEXT,
    website        TEXT,
    description    TEXT,
    market_cap     NUMERIC,
    provider       TEXT,
    profile_json   JSONB,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE companies ADD COLUMN IF NOT EXISTS exchange TEXT;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS sector TEXT;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS industry TEXT;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS country TEXT;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS currency TEXT;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS website TEXT;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS description TEXT;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS market_cap NUMERIC;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS provider TEXT;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS profile_json JSONB;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT now();

CREATE TABLE IF NOT EXISTS transcripts (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id       UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    fiscal_year      INTEGER NOT NULL,
    fiscal_quarter   INTEGER NOT NULL,
    source           TEXT NOT NULL DEFAULT 'local',
    raw_text         TEXT NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (company_id, fiscal_year, fiscal_quarter)
);

CREATE TABLE IF NOT EXISTS transcript_chunks (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    transcript_id   UUID NOT NULL REFERENCES transcripts(id) ON DELETE CASCADE,
    section         TEXT,
    speaker         TEXT,
    chunk_index     INTEGER NOT NULL,
    content         TEXT NOT NULL,
    token_estimate  INTEGER,
    embedding       vector(1536),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_chunks_transcript_id ON transcript_chunks(transcript_id);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON transcript_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 50);

CREATE TABLE IF NOT EXISTS reports (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id              UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    current_transcript_id   UUID NOT NULL REFERENCES transcripts(id),
    prior_transcript_id     UUID REFERENCES transcripts(id),
    report_type             TEXT NOT NULL DEFAULT 'change',
    report_json             JSONB NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS financial_statements (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id            UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    statement_type        TEXT NOT NULL,
    period                TEXT NOT NULL,
    fiscal_year           INTEGER NOT NULL,
    fiscal_quarter        INTEGER NOT NULL DEFAULT 0,
    fiscal_date           DATE,
    revenue               NUMERIC,
    gross_profit          NUMERIC,
    operating_income      NUMERIC,
    net_income            NUMERIC,
    eps                   NUMERIC,
    operating_cash_flow   NUMERIC,
    capital_expenditure   NUMERIC,
    free_cash_flow        NUMERIC,
    total_assets          NUMERIC,
    total_liabilities     NUMERIC,
    total_debt            NUMERIC,
    cash_and_equivalents  NUMERIC,
    current_assets        NUMERIC,
    current_liabilities   NUMERIC,
    data                  JSONB NOT NULL,
    provider              TEXT NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (company_id, statement_type, period, fiscal_year, fiscal_quarter)
);

CREATE INDEX IF NOT EXISTS idx_financial_statements_company_period
    ON financial_statements(company_id, period, fiscal_year DESC, fiscal_quarter DESC);

CREATE TABLE IF NOT EXISTS financial_metrics (
    id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id             UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    period                 TEXT NOT NULL,
    fiscal_year            INTEGER NOT NULL,
    fiscal_quarter         INTEGER NOT NULL DEFAULT 0,
    fiscal_date            DATE,
    revenue                NUMERIC,
    revenue_growth         NUMERIC,
    net_income             NUMERIC,
    net_income_growth      NUMERIC,
    eps                    NUMERIC,
    free_cash_flow         NUMERIC,
    free_cash_flow_margin  NUMERIC,
    gross_margin           NUMERIC,
    operating_margin       NUMERIC,
    net_margin             NUMERIC,
    roe                    NUMERIC,
    roa                    NUMERIC,
    total_debt             NUMERIC,
    current_ratio          NUMERIC,
    debt_to_equity         NUMERIC,
    pe_ratio               NUMERIC,
    price_to_sales         NUMERIC,
    price_to_book          NUMERIC,
    market_cap             NUMERIC,
    data                   JSONB NOT NULL DEFAULT '{}'::jsonb,
    provider               TEXT NOT NULL,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (company_id, period, fiscal_year, fiscal_quarter)
);

CREATE INDEX IF NOT EXISTS idx_financial_metrics_company_period
    ON financial_metrics(company_id, period, fiscal_year DESC, fiscal_quarter DESC);

CREATE TABLE IF NOT EXISTS price_history (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id   UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    price_date   DATE NOT NULL,
    open_price   NUMERIC,
    high_price   NUMERIC,
    low_price    NUMERIC,
    close_price  NUMERIC,
    volume       NUMERIC,
    provider     TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (company_id, price_date)
);

CREATE INDEX IF NOT EXISTS idx_price_history_company_date
    ON price_history(company_id, price_date DESC);
"""


async def init_pool() -> None:
    global _pool
    settings = get_settings()
    _pool = await asyncpg.create_pool(settings.database_url, min_size=2, max_size=10)
    logger.info("Database pool created")


async def close_pool() -> None:
    global _pool
    if _pool:
        await _pool.close()
        logger.info("Database pool closed")


async def run_ddl() -> None:
    async with get_connection() as conn:
        await conn.execute(DDL)
    logger.info("Database schema initialized")


@asynccontextmanager
async def get_connection() -> AsyncGenerator[asyncpg.Connection, None]:
    if _pool is None:
        raise RuntimeError("Database pool not initialized")
    async with _pool.acquire() as conn:
        yield conn
