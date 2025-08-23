import pytest
import time
from unittest.mock import patch, MagicMock

from backend.common.fhir_client import OAuth2ClientCredentials, FHIRClient
from backend.common.config import Settings

@pytest.fixture
def mock_httpx_client():
    with patch('httpx.Client') as mock_client_class:
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client
        yield mock_client

def test_oauth2_fetch_token(mock_httpx_client):
    mock_response = MagicMock()
    mock_response.json.return_value = {"access_token": "new-token", "expires_in": 3600}
    mock_response.raise_for_status.return_value = None
    mock_httpx_client.post.return_value = mock_response

    oauth = OAuth2ClientCredentials("https://token.url/token", "client-id", "client-secret")
    token = oauth._fetch_token()

    assert token == "new-token"
    assert oauth._token == "new-token"
    assert oauth._exp > time.time()
    mock_httpx_client.post.assert_called_once()

def test_oauth2_get_token_cached(mock_httpx_client):
    oauth = OAuth2ClientCredentials("https://token.url/token", "client-id", "client-secret")
    oauth._token = "cached-token"
    oauth._exp = time.time() + 3600

    token = oauth.get_token()

    assert token == "cached-token"
    mock_httpx_client.post.assert_not_called()

def test_oauth2_get_token_expired(mock_httpx_client):
    mock_response = MagicMock()
    mock_response.json.return_value = {"access_token": "new-token", "expires_in": 3600}
    mock_response.raise_for_status.return_value = None
    mock_httpx_client.post.return_value = mock_response

    oauth = OAuth2ClientCredentials("https://token.url/token", "client-id", "client-secret")
    oauth._token = "expired-token"
    oauth._exp = time.time() - 1 # Expired

    token = oauth.get_token()

    assert token == "new-token"
    mock_httpx_client.post.assert_called_once()


@pytest.fixture
def mock_oauth():
    mock = MagicMock(spec=OAuth2ClientCredentials)
    mock.get_token.return_value = "mock-token"
    return mock

def test_fhir_client_get_by_id(mock_httpx_client, mock_oauth):
    mock_response = MagicMock()
    mock_response.json.return_value = {"resourceType": "Patient", "id": "123"}
    mock_response.raise_for_status.return_value = None
    mock_httpx_client.get.return_value = mock_response

    client = FHIRClient("https://fhir.server/api", mock_oauth)
    response = client.get("Patient", "123")

    assert response == {"resourceType": "Patient", "id": "123"}
    mock_httpx_client.get.assert_called_once_with(
        "https://fhir.server/api/Patient/123",
        headers={"Authorization": "Bearer mock-token", "Accept": "application/fhir+json"}
    )

def test_fhir_client_get_by_params(mock_httpx_client, mock_oauth):
    mock_response = MagicMock()
    mock_response.json.return_value = {"resourceType": "Bundle", "entry": []}
    mock_response.raise_for_status.return_value = None
    mock_httpx_client.get.return_value = mock_response

    client = FHIRClient("https://fhir.server/api", mock_oauth)
    params = {"name": "test"}
    response = client.get("Patient", params)

    assert response == {"resourceType": "Bundle", "entry": []}
    mock_httpx_client.get.assert_called_once_with(
        "https://fhir.server/api/Patient",
        headers={"Authorization": "Bearer mock-token", "Accept": "application/fhir+json"},
        params=params
    )

def test_default_fhir_client():
    with patch('backend.common.fhir_client.settings') as mock_settings:
        mock_settings.fhir_base_url = "https://default.fhir.server"
        mock_settings.fhir_oauth_token_url = "https://default.token.url"
        mock_settings.fhir_client_id = "default-id"
        mock_settings.fhir_client_secret = "default-secret"

        from backend.common.fhir_client import default_fhir_client
        client = default_fhir_client()

        assert isinstance(client, FHIRClient)
        assert client.base_url == "https://default.fhir.server"
        assert client.oauth.token_url == "https://default.token.url"
