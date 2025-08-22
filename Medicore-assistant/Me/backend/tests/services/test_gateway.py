import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock, AsyncMock

from backend.services.gateway.main import app, JWTAuthMiddleware

# Disable the auth middleware for most tests
app.user_middleware = [m for m in app.user_middleware if m.cls is not JWTAuthMiddleware]
app.middleware_stack = app.build_middleware_stack()


@pytest.fixture
def mock_fhir():
    with patch('backend.services.gateway.main.fhir') as mock_fhir_client:
        mock_fhir_client.get.return_value = {"resourceType": "Patient", "id": "123"}
        mock_fhir_client.search.return_value = {"resourceType": "Bundle", "entry": []}
        yield mock_fhir_client

@pytest.fixture
def mock_cache():
    with patch('backend.services.gateway.main.get_cached', new_callable=AsyncMock) as mock_get, \
         patch('backend.services.gateway.main.set_cached', new_callable=AsyncMock) as mock_set, \
         patch('backend.services.gateway.main.invalidate_cache', new_callable=AsyncMock) as mock_invalidate:
        mock_get.return_value = None
        yield {
            "get": mock_get,
            "set": mock_set,
            "invalidate": mock_invalidate
        }

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "gateway"

@pytest.mark.asyncio
async def test_search_patients_success(mock_fhir, mock_cache):
    # Now we need to manually set the user on the request state
    # as the middleware is disabled
    with patch('fastapi.Request') as mock_request:
        mock_request.state.user = {"sub": "testuser", "roles": ["clinician"]}
        response = client.get("/fhir/patient/search?name=test")

    assert response.status_code == 200
    mock_cache["get"].assert_called_once()
    mock_fhir.search.assert_called_once_with("Patient", {'name': 'test'})
    mock_cache["set"].assert_called_once()

@pytest.mark.asyncio
async def test_search_patients_cache_hit(mock_fhir, mock_cache):
    with patch('fastapi.Request') as mock_request:
        mock_request.state.user = {"sub": "testuser", "roles": ["clinician"]}
        mock_cache["get"].return_value = {"resourceType": "Bundle", "entry": [{"resource": {"id": "cached-patient"}}]}

        response = client.get("/fhir/patient/search?name=test")

        assert response.status_code == 200
        assert response.json()["entry"][0]["resource"]["id"] == "cached-patient"
        mock_cache["get"].assert_called_once()
        mock_fhir.search.assert_not_called()
        mock_cache["set"].assert_not_called()

@pytest.mark.asyncio
async def test_admin_invalidate_cache_success(mock_cache):
    with patch('fastapi.Request') as mock_request:
        mock_request.state.user = {"sub": "adminuser", "roles": ["admin"]}
        response = client.delete("/cache/Patient?patient=p123")

    assert response.status_code == 200
    mock_cache["invalidate"].assert_called_once_with("Patient", "p123")
