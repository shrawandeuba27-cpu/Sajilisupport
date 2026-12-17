"""Checking the login token that Supabase Auth gives the frontend.

The frontend signs the user in with supabase-js and sends `Authorization: Bearer <token>`
to this API. The token is a JWT signed by Supabase. We check, without calling Supabase on
every request:
  * the signature (newer projects: public keys from the project's JWKS address;
    older projects: the legacy shared secret, only if SUPABASE_JWT_SECRET is set)
  * it has not expired, it was issued by this project (iss) and is meant for logged-in
    users (aud = "authenticated")
"""

import uuid
from dataclasses import dataclass
from functools import lru_cache

import jwt
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError

from app.core.config import settings

ASYMMETRIC_ALGORITHMS = {"ES256", "RS256", "EdDSA"}


class TokenError(Exception):
    """The token is missing a requirement or was not signed by our Supabase project."""


class TokenExpired(TokenError):
    pass


class AuthUnavailable(Exception):
    """We could not fetch Supabase's public keys. That says nothing about the token."""


@dataclass(frozen=True)
class AuthUser:
    id: uuid.UUID
    email: str | None
    is_anonymous: bool
    email_verified: bool = False


@lru_cache(maxsize=1)
def jwks_client() -> PyJWKClient:
    headers = {"apikey": settings.supabase_publishable_key} if settings.supabase_publishable_key else None
    # Supabase caches its key list for about 10 minutes, so 5 minutes here is enough.
    # A token signed with a key we have not seen triggers one refresh automatically.
    return PyJWKClient(settings.jwks_url, cache_jwk_set=True, lifespan=300, timeout=5, headers=headers)


def verify_token(token: str) -> AuthUser:
    try:
        algorithm = jwt.get_unverified_header(token).get("alg")
    except jwt.InvalidTokenError as exc:
        raise TokenError("malformed token") from exc

    # The key is chosen by us from the algorithm family, never from anything else in the
    # token, so a token cannot trick us into using a public key as an HMAC secret.
    if algorithm in ASYMMETRIC_ALGORITHMS:
        try:
            key = jwks_client().get_signing_key_from_jwt(token).key
        except PyJWKClientConnectionError as exc:
            raise AuthUnavailable("could not reach the Supabase key endpoint") from exc
        except PyJWKClientError as exc:
            raise TokenError("no matching signing key") from exc
    elif algorithm == "HS256" and settings.supabase_jwt_secret:
        key = settings.supabase_jwt_secret
    else:
        raise TokenError(f"unsupported signing algorithm: {algorithm}")

    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=[algorithm],
            audience="authenticated",
            issuer=settings.auth_issuer,
            leeway=10,  # seconds of clock difference we tolerate
            options={"require": ["exp", "sub", "aud", "iss"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenExpired("token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError("invalid token") from exc

    try:
        user_id = uuid.UUID(str(claims["sub"]))
    except ValueError as exc:
        raise TokenError("invalid subject") from exc

    meta = claims.get("user_metadata")
    verified = claims.get("email_verified") is True or (isinstance(meta, dict) and meta.get("email_verified") is True)
    return AuthUser(
        id=user_id,
        email=claims.get("email") or None,
        is_anonymous=bool(claims.get("is_anonymous")),
        email_verified=verified,
    )
