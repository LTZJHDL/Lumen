"""Tests for API endpoints."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    res = await client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_get_state_initial(client: AsyncClient):
    res = await client.get("/api/state")
    assert res.status_code == 200
    data = res.json()
    assert data["global_status"] == "IDLE"
    assert data["iteration"] == 0
    assert data["tokens"] == {}


@pytest.mark.asyncio
async def test_reset(client: AsyncClient):
    res = await client.post("/api/reset")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"


@pytest.mark.asyncio
async def test_start_without_goal(client: AsyncClient):
    res = await client.post("/api/start", json={"user_goal": ""})
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_reference_token_crud(client: AsyncClient):
    # Add reference token
    res = await client.post("/api/reference_token", json={"title": "Test Ref", "content": "Some content"})
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    token_id = data["token_id"]

    # Verify it appears in state
    res = await client.get("/api/state")
    state = res.json()
    assert token_id in state["tokens"]
    assert state["tokens"][token_id]["is_reference"] is True

    # Delete reference token
    res = await client.delete(f"/api/reference_token/{token_id}")
    assert res.status_code == 200

    # Verify it's gone
    res = await client.get("/api/state")
    state = res.json()
    assert token_id not in state["tokens"]


@pytest.mark.asyncio
async def test_delete_nonexistent_token(client: AsyncClient):
    res = await client.delete("/api/reference_token/nonexistent-id")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_engine_config(client: AsyncClient):
    res = await client.post("/api/engine_config", json={"top_k": 5})
    assert res.status_code == 200
    data = res.json()
    assert data["top_k"] == 5

    # Verify in state
    res = await client.get("/api/state")
    assert res.json()["top_k"] == 5


@pytest.mark.asyncio
async def test_engine_config_clamps_values(client: AsyncClient):
    res = await client.post("/api/engine_config", json={"top_k": 100})
    assert res.json()["top_k"] == 20

    res = await client.post("/api/engine_config", json={"top_k": -5})
    assert res.json()["top_k"] == 1


@pytest.mark.asyncio
async def test_iterate_when_idle(client: AsyncClient):
    """Iterating when IDLE should not crash."""
    res = await client.post("/api/iterate")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_config_api_masks_key(client: AsyncClient):
    res = await client.get("/api/config/")
    assert res.status_code == 200
    data = res.json()
    key = data["OPENAI_API_KEY"]
    # Key should be masked (either "***" for short keys or "prefix***")
    assert "***" in key
