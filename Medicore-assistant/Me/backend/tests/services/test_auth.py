import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock, AsyncMock

# It's important to set env vars before the app is imported
import os
os.environ['OIDC_ISSUER'] = 'https://fake-issuer.com/.well-known/openid-configuration'
os.environ['OIDC_CLIENT_ID'] = 'test-client-id'
os.environ['OIDC_CLIENT_SECRET'] = 'test-client-secret'

from backend.services.auth.main import app

# Since some tests are async, we need to mark all test functions with @pytest.mark.asyncio
# For synchronous tests, we can disable it with @pytest.mark.asyncio(False)
pytestmark = pytest.mark.asyncio

client = TestClient(app)

@pytest.mark.asyncio(False)
def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "auth", "env": "local"}

@pytest.mark.asyncio(False)
def test_login_success():
    response = client.post("/login", json={"username": "testuser", "password": "password"})
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

@pytest.mark.asyncio(False)
def test_login_no_username():
    response = client.post("/login", json={"password": "password"})
    assert response.status_code == 422 # FastAPI validation error

@pytest.mark.asyncio(False)
def test_login_no_password():
    response = client.post("/login", json={"username": "testuser"})
    assert response.status_code == 422

# --- OIDC Tests ---

@pytest.fixture
def mock_idp():
    with patch('backend.services.auth.main.oauth.idp') as mock:
        # We need to mock the async methods with AsyncMock
        mock.authorize_redirect = AsyncMock()
        mock.authorize_access_token = AsyncMock()
        mock.parse_id_token = AsyncMock()
        yield mock

async def test_oidc_login(mock_idp):
    from fastapi.responses import RedirectResponse
    mock_idp.authorize_redirect.return_value = RedirectResponse(url="https://fake-issuer.com/auth")

    response = client.get("/oidc/login")

    # The TestClient follows redirects by default, so we can't easily check the redirect response.
    # Instead, we just check that our mock was called.
    mock_idp.authorize_redirect.assert_called_once()


async def test_oidc_callback_success(mock_idp):
    mock_idp.authorize_access_token.return_value = {"access_token": "oidc-token"}
    mock_idp.parse_id_token.return_value = {"sub": "oidc-user", "email": "user@oidc.com"}

    response = client.get("/oidc/callback")

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["user"]["sub"] == "oidc-user"

async def test_oidc_callback_error(mock_idp):
    from authlib.integrations.starlette_client import OAuthError
    mock_idp.authorize_access_token.side_effect = OAuthError("Test OAuth Error")

    response = client.get("/oidc/callback")

    assert response.status_code == 400
    assert response.json() == {"error": "Test OAuth Error: "}
