"""Reading and writing the secrets that belong to a connection (tokens, signing secrets)."""

import json
import time

from app.models.channels import ChannelConnection
from app.services import secretbox


def load_secrets(conn: ChannelConnection) -> list[dict]:
    """[{"secret": "...", "expires_at": float | None}]. Raises SecretUnreadable if SECRET_KEY changed."""
    if not conn.secrets_enc:
        return []
    return json.loads(secretbox.unseal(conn.secrets_enc))


def save_secrets(conn: ChannelConnection, secrets: list[dict]) -> None:
    conn.secrets_enc = secretbox.seal(json.dumps(secrets))


def active_secrets(conn: ChannelConnection, now: float | None = None) -> list[str]:
    t = time.time() if now is None else now
    try:
        return [s["secret"] for s in load_secrets(conn) if not s.get("expires_at") or s["expires_at"] > t]
    except (secretbox.SecretUnreadable, secretbox.SecretsNotConfigured):
        return []


def access_token(conn: ChannelConnection) -> str | None:
    if not conn.token_enc:
        return None
    return secretbox.unseal(conn.token_enc)
