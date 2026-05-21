"""
Health endpoint tests — no DB or OpenAI needed.
Uses TestClient with a mocked lifespan so startup/shutdown are no-ops.
"""
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient


@asynccontextmanager
async def _noop_lifespan(app):
    yield


@pytest.fixture()
def client():
    # Patch lifespan before importing app to avoid real DB connection
    with patch("app.main.init_pool", new_callable=AsyncMock), \
         patch("app.main.run_ddl", new_callable=AsyncMock), \
         patch("app.main.close_pool", new_callable=AsyncMock):
        from app.main import app
        app.router.lifespan_context = _noop_lifespan
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c


def test_health_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
