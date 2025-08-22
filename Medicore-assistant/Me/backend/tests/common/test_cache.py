import pytest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime, timedelta, timezone

from backend.common import cache

# Since cache.py is async, we need to mark all test functions with @pytest.mark.asyncio
pytestmark = pytest.mark.asyncio

@pytest.fixture
def mock_asyncpg_pool():
    with patch('asyncpg.create_pool') as mock_create_pool:
        mock_pool = MagicMock()
        mock_conn = AsyncMock()
        mock_pool.acquire.return_value.__aenter__.return_value = mock_conn
        mock_create_pool.return_value = asyncio.Future()
        mock_create_pool.return_value.set_result(mock_pool)

        # Reset the global pool in the cache module before each test
        cache._pool = None

        yield mock_pool, mock_conn

# This test is not async, so we remove the global mark for it
@pytest.mark.asyncio(False)
def test_make_key():
    key1 = cache._make_key("Patient", {"id": "123", "name": "test"})
    key2 = cache._make_key("Patient", {"name": "test", "id": "123"})
    assert key1 == "Patient::id=123&name=test"
    assert key1 == key2

    key3 = cache._make_key("Observation", {})
    assert key3 == "Observation::"

async def test_init_pool(mock_asyncpg_pool):
    mock_pool, mock_conn = mock_asyncpg_pool

    pool = await cache.init_pool()

    assert pool is not None
    mock_conn.execute.assert_called_once()
    assert "CREATE TABLE IF NOT EXISTS fhir_cache" in mock_conn.execute.call_args[0][0]

async def test_get_cached_found(mock_asyncpg_pool):
    mock_pool, mock_conn = mock_asyncpg_pool

    mock_conn.fetchrow.return_value = {
        "response": {"resourceType": "Patient", "id": "123"},
        "fetched_at": datetime.now(timezone.utc)
    }

    result = await cache.get_cached("Patient", {"id": "123"})

    assert result == {"resourceType": "Patient", "id": "123"}
    mock_conn.fetchrow.assert_called_once()

async def test_get_cached_not_found(mock_asyncpg_pool):
    mock_pool, mock_conn = mock_asyncpg_pool
    mock_conn.fetchrow.return_value = None

    result = await cache.get_cached("Patient", {"id": "456"})

    assert result is None
    mock_conn.fetchrow.assert_called_once()

async def test_get_cached_expired(mock_asyncpg_pool):
    mock_pool, mock_conn = mock_asyncpg_pool

    mock_conn.fetchrow.return_value = {
        "response": {"resourceType": "Patient", "id": "123"},
        "fetched_at": datetime.now(timezone.utc) - timedelta(seconds=400)
    }

    result = await cache.get_cached("Patient", {"id": "123"}, max_age_seconds=300)

    assert result is None
    mock_conn.fetchrow.assert_called_once()

async def test_set_cached(mock_asyncpg_pool):
    mock_pool, mock_conn = mock_asyncpg_pool

    resource = "Patient"
    params = {"id": "123"}
    response = {"resourceType": "Patient", "id": "123", "name": "Test Patient"}

    await cache.set_cached(resource, params, response)

    # The first call is for CREATE TABLE, the second for INSERT
    assert mock_conn.execute.call_count == 2

    # Check the second call (the INSERT)
    args, kwargs = mock_conn.execute.call_args_list[1]
    assert "INSERT INTO fhir_cache" in args[0]
    key = cache._make_key(resource, params)
    assert args[1] == key
    assert args[2] == resource
    import json
    assert json.loads(args[3]) == params
    assert json.loads(args[4]) == response


async def test_invalidate_cache_resource(mock_asyncpg_pool):
    mock_pool, mock_conn = mock_asyncpg_pool

    await cache.invalidate_cache("Patient")

    # The last call to execute should be the DELETE
    args, kwargs = mock_conn.execute.call_args
    assert args == ("DELETE FROM fhir_cache WHERE resource=$1", "Patient")

async def test_invalidate_cache_patient(mock_asyncpg_pool):
    mock_pool, mock_conn = mock_asyncpg_pool

    await cache.invalidate_cache("Observation", patient_id="pat123")

    # The last call to execute should be the DELETE
    args, kwargs = mock_conn.execute.call_args
    assert args == ("DELETE FROM fhir_cache WHERE resource=$1 AND params->>'patient'=$2", "Observation", "pat123")
