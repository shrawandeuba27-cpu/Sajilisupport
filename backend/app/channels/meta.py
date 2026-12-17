"""Talking to Meta's Graph API: finishing "Connect with Meta", and sending replies.

Nothing here can be tried against Meta from a development machine without a Meta app, so it follows
Meta's documentation (WhatsApp Cloud API, Messenger Platform, Instagram messaging) and is covered by
tests that stand in for Meta. Try it with a test number / test Page first. See docs/CHANNELS.md.
"""

from datetime import datetime, timedelta, timezone

import httpx

from app.channels import http
from app.core.config import settings

WINDOW = timedelta(hours=24)
PAGE_FIELDS = ["messages", "messaging_postbacks", "feed"]
IG_FIELDS = ["messages", "comments"]


class MetaError(Exception):
    def __init__(self, message: str, status: int | None = None, code: int | None = None, unreachable: bool = False):
        super().__init__(message)
        self.status, self.code, self.unreachable = status, code, unreachable

    @property
    def token_rejected(self) -> bool:
        # Graph error 190 is "access token expired / invalid"; 401 is the same thing at the HTTP level
        return self.code == 190 or self.status == 401


def _url(path: str) -> str:
    return f"https://graph.facebook.com/{settings.meta_graph_version}/{path.lstrip('/')}"


def _call(method: str, path: str, token: str | None = None, params: dict | None = None, body: dict | None = None) -> dict:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        r = http.get_client().request(method, _url(path), params=params, json=body, headers=headers)
    except httpx.HTTPError:
        raise MetaError("Could not reach Meta. Try again in a minute.", unreachable=True)
    if r.status_code >= 400:
        detail: dict = {}
        try:
            parsed = r.json()
            detail = parsed.get("error", {}) if isinstance(parsed, dict) else {}
        except ValueError:
            pass
        message = str(detail.get("message") or f"Meta answered {r.status_code}")[:300]
        raise MetaError(message, status=r.status_code, code=detail.get("code") if isinstance(detail.get("code"), int) else None)
    try:
        data = r.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


# ---- connecting -----------------------------------------------------------------------------------
def exchange_code(code: str) -> str:
    """Embedded Signup returns a short-lived code. Swap it for a business token, server to server."""
    data = _call("GET", "oauth/access_token", params={"client_id": settings.meta_app_id, "client_secret": settings.meta_app_secret, "code": code})
    if not data.get("access_token"):
        raise MetaError("Meta did not return an access token.")
    return str(data["access_token"])


def check_account(channel: str, account_id: str, token: str) -> str:
    """Proves the token can see this account. Returns a human name for it when Meta gives one."""
    fields = {"whatsapp": "display_phone_number,verified_name", "facebook_page": "id,name", "instagram": "id,username"}[channel]
    data = _call("GET", account_id, token, params={"fields": fields})
    return str(data.get("verified_name") or data.get("name") or data.get("username") or data.get("display_phone_number") or account_id)


def subscribe_waba(waba_id: str, token: str) -> None:
    """Without this call the customer's WhatsApp account never sends events to our webhook."""
    _call("POST", f"{waba_id}/subscribed_apps", token)


def register_phone(phone_number_id: str, pin: str, token: str) -> None:
    _call("POST", f"{phone_number_id}/register", token, body={"messaging_product": "whatsapp", "pin": pin})


def subscribe_account(account_id: str, token: str, fields: list[str]) -> None:
    """Messenger and Facebook comments: subscribe the Page. Instagram the same way, with its own fields."""
    _call("POST", f"{account_id}/subscribed_apps", token, params={"subscribed_fields": ",".join(fields)})


# ---- replying ---------------------------------------------------------------------------------------
def window_open(last_inbound: datetime | None, now: datetime | None = None) -> bool:
    """You may reply freely for 24 hours after the customer's last message."""
    if last_inbound is None:
        return False
    now = now or datetime.now(timezone.utc)
    if last_inbound.tzinfo is None:
        last_inbound = last_inbound.replace(tzinfo=timezone.utc)
    return now - last_inbound <= WINDOW


def build_reply(channel: str, account_id: str, to: str, text: str) -> tuple[str, dict]:
    if channel == "whatsapp":
        return f"{account_id}/messages", {"messaging_product": "whatsapp", "to": to.lstrip("+"), "type": "text", "text": {"body": text}}
    if channel in ("facebook_page", "instagram"):
        return f"{account_id}/messages", {"recipient": {"id": to}, "messaging_type": "RESPONSE", "message": {"text": text}}
    raise MetaError(f"Replies on '{channel}' are not sent from here.")


def send_text(channel: str, account_id: str, token: str, to: str, text: str) -> dict:
    path, body = build_reply(channel, account_id, to, text)
    return _call("POST", path, token, body=body)
