import pytest
import time
from unittest.mock import patch, MagicMock

from backend.common.jwks import JWKSFetcher

@pytest.fixture
def mock_httpx_client():
    with patch('httpx.Client') as mock_client_class:
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = {"keys": [{"kid": "test-key", "n": "some-n-value"}]}
        mock_response.raise_for_status.return_value = None
        mock_client.get.return_value = mock_response
        mock_client_class.return_value.__enter__.return_value = mock_client
        yield mock_client

def test_jwks_fetcher_init():
    url = "https://example.com/.well-known/jwks.json"
    ttl = 300
    fetcher = JWKSFetcher(url, ttl)
    assert fetcher.url == url
    assert fetcher.ttl == ttl
    assert fetcher._keys is None
    assert fetcher._expires == 0.0

def test_jwks_fetcher_fetch_success(mock_httpx_client):
    url = "https://example.com/.well-known/jwks.json"
    fetcher = JWKSFetcher(url)

    keys = fetcher._fetch()

    assert keys == {"keys": [{"kid": "test-key", "n": "some-n-value"}]}
    mock_httpx_client.get.assert_called_once_with(url)

def test_jwks_fetcher_get_keys_first_time(mock_httpx_client):
    url = "https://example.com/.well-known/jwks.json"
    fetcher = JWKSFetcher(url)

    keys = fetcher.get_keys()

    assert keys == [{"kid": "test-key", "n": "some-n-value"}]
    assert fetcher._keys == [{"kid": "test-key", "n": "some-n-value"}]
    assert fetcher._expires > time.time()
    mock_httpx_client.get.assert_called_once_with(url)

def test_jwks_fetcher_get_keys_cached(mock_httpx_client):
    url = "https://example.com/.well-known/jwks.json"
    fetcher = JWKSFetcher(url, ttl=600)

    # First call to populate cache
    fetcher.get_keys()
    mock_httpx_client.get.assert_called_once()

    # Second call should use cache
    keys = fetcher.get_keys()

    assert keys == [{"kid": "test-key", "n": "some-n-value"}]
    # The mock client should not be called again
    mock_httpx_client.get.assert_called_once()

def test_jwks_fetcher_get_keys_cache_expired(mock_httpx_client):
    url = "https://example.com/.well-known/jwks.json"
    fetcher = JWKSFetcher(url, ttl=1) # 1 second TTL

    # First call to populate cache
    fetcher.get_keys()
    mock_httpx_client.get.assert_called_once()

    # Wait for cache to expire
    time.sleep(1.1)

    # Second call should re-fetch
    keys = fetcher.get_keys()

    assert keys == [{"kid": "test-key", "n": "some-n-value"}]
    assert mock_httpx_client.get.call_count == 2
