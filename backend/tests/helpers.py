"""Helpers for building Supabase-style login tokens in tests."""

import time
import uuid

import jwt
from cryptography.hazmat.primitives.asymmetric import ec

ISSUER = "https://testproj.supabase.co/auth/v1"
KID = "test-key-1"


def new_ec_key():
    return ec.generate_private_key(ec.SECP256R1())


def jwks_for(private_key, kid: str = KID) -> dict:
    jwk = jwt.algorithms.ECAlgorithm.to_jwk(private_key.public_key(), as_dict=True)
    jwk.update({"kid": kid, "alg": "ES256", "use": "sig"})
    return {"keys": [jwk]}


def make_token(
    key,
    sub: uuid.UUID | str,
    *,
    email: str | None = "agent@example.com",
    alg: str = "ES256",
    kid: str | None = KID,
    expires_in: int | None = 3600,
    audience: str = "authenticated",
    issuer: str = ISSUER,
    **extra_claims,
) -> str:
    claims = {"sub": str(sub), "aud": audience, "iss": issuer, "role": "authenticated", "is_anonymous": False}
    if email is not None:
        claims["email"] = email
    if expires_in is not None:
        claims["exp"] = int(time.time()) + expires_in
    claims.update(extra_claims)
    headers = {"kid": kid} if kid else {}
    return jwt.encode(claims, key, algorithm=alg, headers=headers)
