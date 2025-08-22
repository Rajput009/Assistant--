import pytest
from unittest.mock import patch, MagicMock
from jose import jwt, JWTError
from datetime import datetime, timedelta, timezone

from backend.common.security import create_access_token, verify_access_token
from backend.common.config import Settings

@pytest.fixture
def mock_settings():
    settings = Settings(jwt_secret="test-secret", jwt_alg="HS256")
    with patch('backend.common.security.settings', settings):
        yield settings

def test_create_access_token(mock_settings):
    sub = "testuser"
    roles = ["admin"]
    token = create_access_token(sub, roles, expires_minutes=15)

    payload = jwt.decode(token, mock_settings.jwt_secret, algorithms=[mock_settings.jwt_alg])

    assert payload["sub"] == sub
    assert payload["roles"] == roles
    assert "iat" in payload
    assert "exp" in payload

    now = datetime.now(timezone.utc)
    assert payload["exp"] > now.timestamp()
    assert payload["exp"] < (now + timedelta(minutes=16)).timestamp()

def test_verify_access_token_hs256_success(mock_settings):
    token = create_access_token("testuser", ["viewer"])

    payload = verify_access_token(token)

    assert payload["sub"] == "testuser"
    assert payload["roles"] == ["viewer"]

def test_verify_access_token_invalid_signature(mock_settings):
    token = create_access_token("testuser", ["viewer"])
    # Tamper with the token
    tampered_token = token[:-2] + "xx"

    with pytest.raises(JWTError):
        verify_access_token(tampered_token)

def test_verify_access_token_expired(mock_settings):
    token = create_access_token("testuser", ["viewer"], expires_minutes=-1)

    with pytest.raises(JWTError):
        verify_access_token(token)

def test_verify_access_token_missing_sub(mock_settings):
    # Manually craft a token without a 'sub' claim
    now = datetime.now(timezone.utc)
    payload = {
        "roles": ["viewer"],
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=15)).timestamp()),
    }
    token = jwt.encode(payload, mock_settings.jwt_secret, algorithm=mock_settings.jwt_alg)

    with pytest.raises(JWTError, match="sub claim missing"):
        verify_access_token(token)

# --- RS256 Tests ---

# This is a real private key for testing purposes.
# In a real application, this would be kept secret.
TEST_RSA_PRIVATE_KEY = {
    "kty": "RSA",
    "d": "d_test_value",
    "e": "AQAB",
    "n": "n_test_value",
    "p": "p_test_value",
    "q": "q_test_value",
    "dp": "dp_test_value",
    "dq": "dq_test_value",
    "qi": "qi_test_value",
    "kid": "test-key-1"
}

TEST_RSA_PUBLIC_KEY = {
    "kty": "RSA",
    "e": "AQAB",
    "n": "n_test_value",
    "kid": "test-key-1"
}

@pytest.fixture
def mock_jwks_fetcher():
    mock_fetcher = MagicMock()
    mock_fetcher.get_keys.return_value = [TEST_RSA_PUBLIC_KEY]
    with patch('backend.common.security._get_jwks_fetcher') as mock_get_fetcher:
        mock_get_fetcher.return_value = mock_fetcher
        yield mock_fetcher

def create_rs256_token(sub: str, roles: list[str]):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": sub,
        "roles": roles,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=15)).timestamp()),
    }
    headers = {"kid": "test-key-1", "alg": "RS256"}
    # This is a simplified encode, as python-jose doesn't directly support JWK dicts for signing
    # In a real scenario, you'd use a library that can handle this, or load the key properly.
    # For this test, we will assume the token is valid and focus on the verification logic.
    # We will mock the jwt.decode call within the verify_access_token function for RS256 path.
    return "dummy_rs256_token"


@patch('jose.jwt.decode')
def test_verify_access_token_rs256_success(mock_decode, mock_jwks_fetcher):
    sub = "testuser_rs256"
    roles = ["clinician"]

    # The dummy token's header will be checked, so it needs to be a valid JWT structure
    header = '{"alg": "RS256", "kid": "test-key-1"}'
    payload_part = '{"sub": "testuser_rs256", "roles": ["clinician"]}'
    signature = ""

    import base64
    def b64_encode(s):
        return base64.urlsafe_b64encode(s.encode()).rstrip(b'=').decode()

    token = f"{b64_encode(header)}.{b64_encode(payload_part)}.{signature}"

    mock_decode.return_value = {
        "sub": sub,
        "roles": roles
    }

    payload = verify_access_token(token)

    assert payload["sub"] == sub
    assert payload["roles"] == roles
    mock_decode.assert_called_once()
    # The key used for decoding should be the one from our mock fetcher
    # We can inspect the call arguments to mock_decode
    args, kwargs = mock_decode.call_args
    assert args[1] == TEST_RSA_PUBLIC_KEY
    assert kwargs['algorithms'] == ["RS256"]

def test_verify_access_token_rs256_no_jwks_config(mock_settings):
    # Ensure no mock fetcher is in place
    with patch('backend.common.security._get_jwks_fetcher') as mock_get_fetcher:
        mock_get_fetcher.return_value = None

        header = '{"alg": "RS256", "kid": "test-key-1"}'
        payload_part = '{"sub": "testuser_rs256", "roles": ["clinician"]}'
        signature = ""

        import base64
        def b64_encode(s):
            return base64.urlsafe_b64encode(s.encode()).rstrip(b'=').decode()

        token = f"{b64_encode(header)}.{b64_encode(payload_part)}.{signature}"

        with pytest.raises(JWTError, match="no JWKS configured"):
            verify_access_token(token)

def test_verify_access_token_rs256_kid_not_found(mock_jwks_fetcher):
    header = '{"alg": "RS256", "kid": "unknown-key"}'
    payload_part = '{"sub": "test"}'
    signature = ""
    import base64
    def b64_encode(s):
        return base64.urlsafe_b64encode(s.encode()).rstrip(b'=').decode()
    token = f"{b64_encode(header)}.{b64_encode(payload_part)}.{signature}"

    with pytest.raises(JWTError, match="matching JWK not found"):
        verify_access_token(token)
