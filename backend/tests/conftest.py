import pytest
import pytest_asyncio
import sys
import os

# Add backend root to path so imports work
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from httpx import AsyncClient, ASGITransport
from main import app, engine


@pytest.fixture(autouse=True)
def reset_engine():
    """Reset engine state before each test."""
    engine.tokens.clear()
    engine.iteration = 0
    engine.global_status = "IDLE"
    engine.final_answer = None
    engine.global_goal = ""
    engine.history_snapshots.clear()
    yield


@pytest_asyncio.fixture
async def client():
    """Async HTTP client for testing FastAPI endpoints."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
