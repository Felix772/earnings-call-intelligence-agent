import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .db import close_pool, init_pool, run_ddl
from .routes import ask, health, ingest, reports

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up: connecting to database...")
    await init_pool()
    await run_ddl()
    logger.info("Database ready.")
    yield
    logger.info("Shutting down: closing database pool...")
    await close_pool()


app = FastAPI(
    title="Earnings Call Intelligence Agent",
    description=(
        "AI-powered research workflow for earnings call transcripts. "
        "Provides RAG-based Q&A and quarter-over-quarter change analysis. "
        "NOT investment advice — for research support only."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(ingest.router)
app.include_router(ask.router)
app.include_router(reports.router)
