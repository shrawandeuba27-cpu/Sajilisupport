"""Checking Supabase login tokens: what is accepted and what is refused."""

import uuid

import jwt
import pytest
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError

from app.core import security
from app.core.config import settings
from tests.helpers import ISSUER, make_token, new_ec_key

USER = uuid.uuid4()


def test_valid_es256_token_is_accepted(signing_key):
    user = security.verify_token(make_token(signing_key, USER, email="a@b.com"))
    assert user.id == USER
    assert user.email == "a@b.com"
    assert user.is_anonymous is False


def test_expired_token(signing_key):
    with pytest.raises(security.TokenExpired):
        security.verify_token(make_token(signing_key, USER, expires_in=-60))


def test_token_without_expiry_is_refused(signing_key):
    with pytest.raises(security.TokenError):
        security.verify_token(make_token(signing_key, USER, expires_in=None))


def test_wrong_audience_and_issuer(signing_key):
    with pytest.raises(security.TokenError):
        security.verify_token(make_token(signing_key, USER, audience="anon"))
    with pytest.raises(security.TokenError):
        security.verify_token(make_token(signing_key, USER, issuer="https://other-project.supabase.co/auth/v1"))


def test_token_signed_by_someone_else(signing_key):
    # same key id, different private key: the signature cannot match
    with pytest.raises(security.TokenError):
        security.verify_token(make_token(new_ec_key(), USER))


def test_unknown_key_id(signing_key):
    with pytest.raises(security.TokenError):
        security.verify_token(make_token(signing_key, USER, kid="not-in-the-key-list"))


def test_alg_none_is_refused():
    token = jwt.encode({"sub": str(USER), "aud": "authenticated", "iss": ISSUER, "exp": 9999999999}, None, algorithm="none")
    with pytest.raises(security.TokenError):
        security.verify_token(token)


def test_garbage_is_refused():
    with pytest.raises(security.TokenError):
        security.verify_token("not.a.jwt")


def test_non_uuid_subject_is_refused(signing_key):
    with pytest.raises(security.TokenError):
        security.verify_token(make_token(signing_key, "not-a-uuid"))


def test_legacy_hs256_token_accepted_only_when_secret_is_configured(monkeypatch):
    token = make_token(settings.supabase_jwt_secret, USER, alg="HS256", kid=None)
    assert security.verify_token(token).id == USER

    monkeypatch.setattr(settings, "supabase_jwt_secret", "")
    with pytest.raises(security.TokenError):
        security.verify_token(token)


def test_public_key_cannot_be_used_as_an_hmac_secret(signing_key, monkeypatch):
    """The classic algorithm-confusion attack: sign HS256 with the public key as the secret."""
    from cryptography.hazmat.primitives import serialization

    public_pem = signing_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    forged = _forge_hs256_with(public_pem)
    with pytest.raises(security.TokenError):
        security.verify_token(forged)
    monkeypatch.setattr(settings, "supabase_jwt_secret", "")
    with pytest.raises(security.TokenError):
        security.verify_token(forged)


def _forge_hs256_with(secret_bytes: bytes) -> str:
    # PyJWT refuses to HMAC-sign with a PEM key by default, so build the token by hand,
    # the way an attacker would.
    import base64
    import hashlib
    import hmac
    import json

    def b64(data: bytes) -> bytes:
        return base64.urlsafe_b64encode(data).rstrip(b"=")

    header = b64(json.dumps({"alg": "HS256", "typ": "JWT", "kid": "test-key-1"}).encode())
    payload = b64(json.dumps({"sub": str(USER), "aud": "authenticated", "iss": ISSUER, "exp": 9999999999}).encode())
    signature = b64(hmac.new(secret_bytes, header + b"." + payload, hashlib.sha256).digest())
    return (header + b"." + payload + b"." + signature).decode()


def test_unreachable_key_endpoint_is_not_reported_as_a_bad_token(signing_key, monkeypatch):
    def down(self):
        raise PyJWKClientConnectionError("down")

    security.jwks_client.cache_clear()
    monkeypatch.setattr(PyJWKClient, "fetch_data", down)
    with pytest.raises(security.AuthUnavailable):
        security.verify_token(make_token(signing_key, USER))
