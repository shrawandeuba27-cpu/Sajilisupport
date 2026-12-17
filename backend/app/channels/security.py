"""Signature checks and key helpers.

Every check runs on the raw request bytes. Never verify a re-serialised copy of the JSON:
one changed space or escaped character gives a different hash.
"""

import hashlib
import hmac
import secrets
import time

SIG_VERSION = "v1"


def _hmac_hex(secret: str, data: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), data, hashlib.sha256).hexdigest()


def same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


# ---- Meta (WhatsApp, Messenger, Instagram) -------------------------------------------------
def verify_meta_signature(raw: bytes, header: str | None, app_secret: str) -> bool:
    """X-Hub-Signature-256 is 'sha256=' + HMAC-SHA256(app secret, raw body)."""
    if not header or not app_secret or not header.startswith("sha256="):
        return False
    return same(_hmac_hex(app_secret, raw), header[len("sha256="):])


def sign_meta(raw: bytes, app_secret: str) -> str:
    """Used by tests to produce what Meta would send."""
    return "sha256=" + _hmac_hex(app_secret, raw)


# ---- Partners (a company like Daraz calling us, and us calling them back) -----------------------
def sign_enterprise(secret: str, timestamp: str, raw: bytes) -> str:
    """X-Sajilo-Signature: v1=<hex>, where hex = HMAC-SHA256(secret, '<timestamp>.<raw body>')."""
    return f"{SIG_VERSION}=" + _hmac_hex(secret, f"{timestamp}.".encode("utf-8") + raw)


def verify_enterprise(secrets_: list[str], timestamp: str | None, signature_header: str | None, raw: bytes, tolerance: int = 300, now: float | None = None) -> str | None:
    """Return None when the request is good, otherwise a short error code.

    The header may hold several signatures ('v1=aaa, v1=bbb'). During a secret rotation the sender
    can sign with both the old and the new secret, and either one is accepted."""
    if not timestamp or not signature_header:
        return "missing_signature"
    try:
        ts = int(timestamp)
    except ValueError:
        return "bad_timestamp"
    current = time.time() if now is None else now
    if abs(current - ts) > tolerance:
        return "stale_timestamp"
    given = [p.strip() for p in signature_header.split(",") if p.strip().startswith(SIG_VERSION + "=")]
    if not given:
        return "bad_signature"
    for secret in secrets_:
        expected = sign_enterprise(secret, timestamp, raw)
        if any(same(expected, g) for g in given):
            return None
    return "bad_signature"


# ---- TikTok (PROVISIONAL) ---------------------------------------------------------------------
def verify_tiktok_signature(raw: bytes, header: str | None, client_secret: str, tolerance: int = 300, now: float | None = None) -> bool:
    """PROVISIONAL. Assumes 'TikTok-Signature: t=<unix>,s=<hex>' with s = HMAC-SHA256(secret, '<t>.<body>').

    TikTok's Business Messaging pages could not be read while this was written, so check this scheme
    against the documentation you get when TikTok approves your access, before you rely on it."""
    if not header or not client_secret:
        return False
    parts = dict(p.split("=", 1) for p in header.split(",") if "=" in p)
    t, s = parts.get("t"), parts.get("s")
    if not t or not s or not t.isdigit():
        return False
    current = time.time() if now is None else now
    if abs(current - int(t)) > tolerance:
        return False
    return same(_hmac_hex(client_secret, f"{t}.".encode("utf-8") + raw), s)


# ---- Keys -------------------------------------------------------------------------------------
def hash_api_key(key: str) -> str:
    # The key is 24 random bytes, so a plain SHA-256 is enough: there is nothing to guess or brute force.
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def new_api_key(env: str = "live") -> tuple[str, str, str]:
    """Returns (plain key, hash, hint). Show the plain key once, store only the hash and the hint."""
    key = f"sk_{env}_" + secrets.token_urlsafe(24)
    return key, hash_api_key(key), "…" + key[-4:]


def new_signing_secret() -> str:
    return "whsec_" + secrets.token_hex(24)


def new_connection_id() -> str:
    return "wh_" + secrets.token_hex(6)
