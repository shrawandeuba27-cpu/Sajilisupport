"""Connected channels and the partner API, on a real database. Meta and the partner's server are played by a fake."""

import copy
import json
import time
import uuid

import httpx
import pytest
from cryptography.fernet import Fernet
from sqlalchemy import text

from app.channels import http as channel_http
from app.channels import meta, urlcheck
from app.channels.security import sign_enterprise, sign_meta
from app.core.config import settings
from app.core.database import engine
from app.services import secretbox
from tests import channel_fixtures as fx

APP_SECRET = "meta-app-secret"
VERIFY = "verify-me"
TT_SECRET = "tt-secret"


def sql(query, **params):
    with engine.begin() as conn:
        result = conn.execute(text(query), params)
        return result.all() if result.returns_rows else []


def code(response):
    return response.json()["detail"]["code"]


class Fake:
    """Stands in for every server we call: Meta's Graph API and the partner's callback address."""

    def __init__(self):
        self.calls: list[httpx.Request] = []
        self.sleeps: list[float] = []
        self.responder = self.ok

    def ok(self, request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": "X", "name": "Demo Account", "access_token": "biz-token", "success": True})

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        return self.responder(request)

    def paths(self):
        return [c.url.path.split("/", 2)[2] if c.url.host == "graph.facebook.com" else c.url.path for c in self.calls]

    def body(self, i=-1):
        return json.loads(self.calls[i].content or b"{}")


@pytest.fixture
def fake(monkeypatch):
    f = Fake()
    monkeypatch.setattr(settings, "meta_app_secret", APP_SECRET)
    monkeypatch.setattr(settings, "meta_app_id", "APP1")
    monkeypatch.setattr(settings, "meta_verify_token", VERIFY)
    monkeypatch.setattr(settings, "tiktok_client_secret", TT_SECRET)
    monkeypatch.setattr(settings, "secret_key", Fernet.generate_key().decode())
    monkeypatch.setattr(settings, "public_base_url", "https://api.test")
    client = httpx.Client(transport=httpx.MockTransport(f.handle), follow_redirects=False)
    monkeypatch.setattr(channel_http, "get_client", lambda: client)
    monkeypatch.setattr(urlcheck, "resolve_host", lambda host, port: ["93.184.216.34"])
    monkeypatch.setattr(time, "sleep", lambda s: f.sleeps.append(s))
    return f


def wa(text_="maile order gareko 3 din vayo ajhai aayena", phone_id="PN1", wamid="wamid.1", age_hours=0.0, sender="9779811111111", name="Sita Rai"):
    ts = str(int(time.time() - age_hours * 3600))
    return {"object": "whatsapp_business_account", "entry": [{"id": "WABA1", "changes": [{"field": "messages", "value": {
        "messaging_product": "whatsapp", "metadata": {"phone_number_id": phone_id},
        "contacts": [{"profile": {"name": name}, "wa_id": sender}],
        "messages": [{"from": sender, "id": wamid, "timestamp": ts, "type": "text", "text": {"body": text_}}]}}]}]}


def meta_post(ws, path, payload, secret=APP_SECRET, signature=None):
    raw = json.dumps(payload).encode()
    sig = signature if signature is not None else sign_meta(raw, secret)
    return ws.client.post(path, content=raw, headers={"X-Hub-Signature-256": sig, "Content-Type": "application/json"})


def connect(ws, channel="whatsapp", account="PN1", name="Support", headers=None, **extra):
    r = ws.client.post("/sources/meta", json={"channel": channel, "name": name, "account_id": account, "token": "page-token", **extra}, headers=headers or ws.h)
    assert r.status_code == 201, r.text
    return r.json()


def second_company(ws, auth, make_user, name="Zeta"):
    other = make_user(f"o@{name.lower()}.com")
    created = ws.client.post("/companies", json={"name": name}, headers=auth(other, email=f"o@{name.lower()}.com")).json()
    return auth(other, uuid.UUID(created["id"]), email=f"o@{name.lower()}.com")


# =============================================================================================
#  Connecting a channel
# =============================================================================================
def test_connecting_whatsapp_checks_the_token_registers_the_number_and_turns_on_delivery(ws, fake):
    out = connect(ws, waba_id="WABA1", pin="123456")
    assert out["kind"] == "WhatsApp" and out["status"] == "Connected" and out["accountId"] == "PN1" and out["subscribed"] is True
    assert fake.paths() == ["PN1", "PN1/register", "WABA1/subscribed_apps"]
    assert all(c.headers["authorization"] == "Bearer page-token" for c in fake.calls)
    assert fake.body(1) == {"messaging_product": "whatsapp", "pin": "123456"}


def test_a_connected_channel_shows_in_sources_and_in_the_workspace(ws, fake):
    connect(ws, name="DemoMart WhatsApp")
    s = ws.client.get("/sources", headers=ws.h).json()
    assert [x["name"] for x in s["sources"]] == ["DemoMart WhatsApp"]
    assert s["webhooks"] == {k: f"https://api.test/channels/{k}/webhook" for k in ("whatsapp", "messenger", "instagram", "tiktok")}
    assert (s["metaConfigured"], s["verifyTokenSet"], s["secretsConfigured"]) == (True, True, True)
    assert ws.client.get("/workspace", headers=ws.h).json()["settings"]["sources"][0]["name"] == "DemoMart WhatsApp"


def test_the_access_token_is_stored_encrypted_and_never_returned(ws, fake):
    out = connect(ws, waba_id="WABA1")
    row = sql("select token_enc from channel_connections where id = :i", i=out["id"])[0][0]
    assert "page-token" not in row and secretbox.unseal(row) == "page-token"
    everything = json.dumps([out, ws.client.get("/sources", headers=ws.h).json(), ws.client.get("/workspace", headers=ws.h).json(), ws.client.get("/audit", headers=ws.h).json()])
    assert "page-token" not in everything and row not in everything


def test_connecting_with_the_code_from_metas_login_window(ws, fake):
    r = ws.client.post("/sources/meta", json={"channel": "whatsapp", "name": "WA", "account_id": "PN1", "code": "abc", "waba_id": "WABA1", "pin": "123456"}, headers=ws.h)
    assert r.status_code == 201, r.text
    assert fake.paths() == ["oauth/access_token", "PN1", "PN1/register", "WABA1/subscribed_apps"]
    q = dict(fake.calls[0].url.params)
    assert q == {"client_id": "APP1", "client_secret": APP_SECRET, "code": "abc"}
    assert secretbox.unseal(sql("select token_enc from channel_connections")[0][0]) == "biz-token"
    assert fake.calls[1].headers["authorization"] == "Bearer biz-token"


def test_whatsapp_without_a_business_account_id_is_saved_but_not_subscribed(ws, fake):
    assert connect(ws)["subscribed"] is False
    assert len(fake.calls) == 1


def test_a_facebook_page_is_subscribed_to_messages_and_comments(ws, fake):
    out = connect(ws, "facebook_page", "PAGE1")
    assert out["kind"] == "Messenger" and out["subscribed"] is True
    sub = fake.calls[-1]
    assert sub.url.path.endswith("/PAGE1/subscribed_apps") and sub.method == "POST"
    assert sub.url.params["subscribed_fields"] == "messages,messaging_postbacks,feed"


def test_an_instagram_account_is_subscribed_to_messages_and_comments(ws, fake):
    connect(ws, "instagram", "IG1")
    assert fake.calls[-1].url.params["subscribed_fields"] == "messages,comments"


def test_either_a_token_or_a_code_not_both_or_neither(ws, fake):
    base = {"channel": "whatsapp", "name": "WA", "account_id": "PN1"}
    for extra in ({}, {"token": "t", "code": "c"}):
        r = ws.client.post("/sources/meta", json={**base, **extra}, headers=ws.h)
        assert r.status_code == 422 and code(r) == "token_or_code"
    assert fake.calls == []


@pytest.mark.parametrize("patch", [{"channel": "tiktok"}, {"channel": "api"}, {"account_id": "has space"}, {"account_id": "x" * 80}, {"name": "   "}, {"pin": "12"}, {"waba_id": "bad id!"}])
def test_bad_connection_details_are_refused_before_meta_is_called(ws, fake, patch):
    body = {"channel": "whatsapp", "name": "WA", "account_id": "PN1", "token": "t", **patch}
    assert ws.client.post("/sources/meta", json=body, headers=ws.h).status_code == 422
    assert fake.calls == []


def test_a_token_meta_rejects_is_reported_and_nothing_is_saved(ws, fake):
    fake.responder = lambda r: httpx.Response(400, json={"error": {"message": "Invalid OAuth access token.", "code": 190}})
    r = ws.client.post("/sources/meta", json={"channel": "facebook_page", "name": "P", "account_id": "PAGE1", "token": "bad"}, headers=ws.h)
    assert r.status_code == 422 and code(r) == "meta_rejected" and "Invalid OAuth access token" in r.json()["detail"]["message"]
    assert "bad" not in r.text.replace("Invalid", "")
    assert sql("select count(*) from channel_connections")[0][0] == 0


def test_when_meta_cannot_be_reached_the_answer_says_so(ws, fake):
    def boom(request):
        raise httpx.ConnectError("down")
    fake.responder = boom
    r = ws.client.post("/sources/meta", json={"channel": "whatsapp", "name": "WA", "account_id": "PN1", "token": "t"}, headers=ws.h)
    assert r.status_code == 502 and code(r) == "meta_unreachable"


def test_an_account_can_belong_to_only_one_workspace(ws, fake, auth, make_user):
    connect(ws)
    zeta = second_company(ws, auth, make_user)
    r = ws.client.post("/sources/meta", json={"channel": "whatsapp", "name": "Mine", "account_id": "PN1", "token": "t"}, headers=zeta)
    assert r.status_code == 409 and code(r) == "already_connected"
    assert connect(ws, "facebook_page", "PN1")["kind"] == "Messenger"  # the same id on another platform is a different account


def test_connecting_your_own_account_again_replaces_the_token_instead_of_failing(ws, fake):
    """A token expires, the connection shows Needs attention, and the admin connects it again."""
    first = connect(ws)
    before = sql("select token_enc from channel_connections")[0][0]
    sql("update channel_connections set status = 'needs_attention', status_detail = 'Token expired'")
    r = ws.client.post("/sources/meta", json={"channel": "whatsapp", "name": "WhatsApp (renamed)", "account_id": "PN1", "token": "a-new-token"}, headers=ws.h)
    assert r.status_code == 200, r.text
    assert r.json()["id"] == first["id"] and r.json()["status"] == "Connected" and r.json()["name"] == "WhatsApp (renamed)"
    rows = sql("select status, status_detail, token_enc from channel_connections")
    assert len(rows) == 1 and rows[0][0] == "active" and rows[0][1] is None and rows[0][2] != before
    assert "Reconnected a channel" in [e["action"] for e in ws.client.get("/audit", headers=ws.h).json()["entries"]]


def test_nothing_can_be_stored_without_a_secret_key(ws, fake, monkeypatch):
    monkeypatch.setattr(settings, "secret_key", "")
    r = ws.client.post("/sources/meta", json={"channel": "whatsapp", "name": "WA", "account_id": "PN1", "token": "t"}, headers=ws.h)
    assert r.status_code == 503 and code(r) == "secrets_not_configured" and "SECRET_KEY" in r.json()["detail"]["message"]
    assert fake.calls == []
    assert ws.client.get("/sources", headers=ws.h).json()["secretsConfigured"] is False


def test_the_login_code_path_needs_the_meta_app_settings(ws, fake, monkeypatch):
    monkeypatch.setattr(settings, "meta_app_id", "")
    r = ws.client.post("/sources/meta", json={"channel": "whatsapp", "name": "WA", "account_id": "PN1", "code": "c"}, headers=ws.h)
    assert r.status_code == 503 and code(r) == "meta_not_configured"


def test_only_admins_connect_pause_and_remove_channels(ws, fake):
    out = connect(ws)
    _, manager = ws.member("manager", "m@acme.com")
    _, agent = ws.member("agent", "a@acme.com")
    for h in (manager, agent):
        assert ws.client.post("/sources/meta", json={"channel": "instagram", "name": "I", "account_id": "IG1", "token": "t"}, headers=h).status_code == 403
        assert ws.client.patch(f"/sources/{out['id']}", json={"status": "Paused"}, headers=h).status_code == 403
        assert ws.client.delete(f"/sources/{out['id']}", headers=h).status_code == 403
        assert ws.client.get("/sources", headers=h).json()["sources"][0]["id"] == out["id"]  # everyone may look


def test_pausing_resuming_renaming_and_removing_a_channel_is_audited(ws, fake):
    out = connect(ws)
    p = ws.client.patch(f"/sources/{out['id']}", json={"status": "Paused"}, headers=ws.h).json()
    assert p["status"] == "Paused"
    r = ws.client.patch(f"/sources/{out['id']}", json={"status": "Connected", "name": "  Main   line "}, headers=ws.h).json()
    assert (r["status"], r["name"]) == ("Connected", "Main line")
    assert ws.client.delete(f"/sources/{out['id']}", headers=ws.h).status_code == 204
    assert ws.client.get("/sources", headers=ws.h).json()["sources"] == []
    actions = [e["action"] for e in ws.client.get("/audit", params={"type": "settings"}, headers=ws.h).json()["entries"]]
    assert actions[:4] == ["Removed a channel", "Turned a channel on", "Paused a channel", "Connected a channel"]


def test_one_company_cannot_touch_anothers_channel(ws, fake, auth, make_user):
    out = connect(ws)
    zeta = second_company(ws, auth, make_user)
    assert ws.client.patch(f"/sources/{out['id']}", json={"status": "Paused"}, headers=zeta).status_code == 404
    assert ws.client.delete(f"/sources/{out['id']}", headers=zeta).status_code == 404
    assert ws.client.get("/sources", headers=zeta).json()["sources"] == []


# =============================================================================================
#  Messages arriving from Meta
# =============================================================================================
def test_meta_asks_for_the_verify_token_and_gets_the_challenge_back(ws, fake):
    for name in ("whatsapp", "messenger", "instagram"):
        r = ws.client.get(f"/channels/{name}/webhook", params={"hub.mode": "subscribe", "hub.verify_token": VERIFY, "hub.challenge": "1158201444"})
        assert r.status_code == 200 and r.text == "1158201444"
    bad = ws.client.get("/channels/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "nope", "hub.challenge": "1"})
    assert bad.status_code == 403 and code(bad) == "verify_token_mismatch"
    assert ws.client.get("/channels/whatsapp/webhook", params={"hub.verify_token": VERIFY, "hub.challenge": "1"}).status_code == 403


def test_the_verify_handshake_fails_when_no_token_is_configured(ws, fake, monkeypatch):
    monkeypatch.setattr(settings, "meta_verify_token", "")
    r = ws.client.get("/channels/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "", "hub.challenge": "1"})
    assert r.status_code == 403


def test_a_whatsapp_message_lands_in_the_connected_workspace(ws, fake):
    src = connect(ws)
    r = meta_post(ws, "/channels/whatsapp/webhook", wa())
    assert r.status_code == 200 and r.json() == {"received": 1, "accepted": 1, "duplicates": 0, "dropped": 0, "failed": 0}
    [m] = ws.inbox()["messages"]
    assert m["channel"] == "WhatsApp" and m["kind"] == "dm" and m["text"] == "maile order gareko 3 din vayo ajhai aayena"
    assert m["customer"]["name"] == "Sita Rai" and m["customer"]["phone"] == "+9779811111111" and m["status"] == "New"
    assert m["category"] == "Delivery" and m["lang"] == "Roman Nepali"
    assert any("Received via WhatsApp" in a["text"] for a in m["activity"])
    assert ws.client.get("/sources", headers=ws.h).json()["sources"][0]["lastEventAt"] is not None
    assert src["id"]


def test_a_message_that_fails_the_signature_check_is_refused_and_nothing_is_stored(ws, fake):
    connect(ws)
    for sig in (None, "sha256=" + "0" * 64, "garbage"):
        r = meta_post(ws, "/channels/whatsapp/webhook", wa(), signature=sig if sig else "")
        assert r.status_code == 403 and code(r) == "invalid_signature"
    assert meta_post(ws, "/channels/whatsapp/webhook", wa(), secret="someone-else").status_code == 403
    assert ws.client.post("/channels/whatsapp/webhook", json=wa()).status_code == 403  # no signature header at all
    assert ws.inbox()["messages"] == []


def test_without_an_app_secret_the_webhook_says_it_is_not_set_up(ws, fake, monkeypatch):
    monkeypatch.setattr(settings, "meta_app_secret", "")
    r = meta_post(ws, "/channels/whatsapp/webhook", wa(), signature="sha256=00")
    assert r.status_code == 503 and code(r) == "channel_not_configured"


def test_a_signed_body_that_is_not_a_payload_is_a_400(ws, fake):
    raw = b"not json at all"
    r = ws.client.post("/channels/whatsapp/webhook", content=raw, headers={"X-Hub-Signature-256": sign_meta(raw, APP_SECRET)})
    assert r.status_code == 400 and code(r) == "invalid_payload"
    raw = b'{"object":"page","entry":"oops"}'
    r = ws.client.post("/channels/messenger/webhook", content=raw, headers={"X-Hub-Signature-256": sign_meta(raw, APP_SECRET)})
    assert r.status_code == 400 and code(r) == "invalid_payload"


def test_a_message_for_an_account_nobody_connected_is_dropped_quietly(ws, fake):
    connect(ws)
    r = meta_post(ws, "/channels/whatsapp/webhook", wa(phone_id="SOMEONE_ELSE"))
    assert r.status_code == 200 and r.json()["dropped"] == 1 and r.json()["accepted"] == 0
    assert ws.inbox()["messages"] == []


def test_a_paused_channel_stops_accepting_messages_and_resumes(ws, fake):
    src = connect(ws)
    ws.client.patch(f"/sources/{src['id']}", json={"status": "Paused"}, headers=ws.h)
    assert meta_post(ws, "/channels/whatsapp/webhook", wa(wamid="wamid.P")).json()["dropped"] == 1
    ws.client.patch(f"/sources/{src['id']}", json={"status": "Connected"}, headers=ws.h)
    assert meta_post(ws, "/channels/whatsapp/webhook", wa(wamid="wamid.P")).json()["accepted"] == 1


def test_a_removed_channel_no_longer_accepts_messages_but_keeps_its_old_ones(ws, fake):
    src = connect(ws)
    meta_post(ws, "/channels/whatsapp/webhook", wa())
    ws.client.delete(f"/sources/{src['id']}", headers=ws.h)
    assert meta_post(ws, "/channels/whatsapp/webhook", wa(wamid="wamid.2")).json()["dropped"] == 1
    assert len(ws.inbox()["messages"]) == 1


def test_the_same_delivery_twice_is_stored_once(ws, fake):
    connect(ws)
    assert meta_post(ws, "/channels/whatsapp/webhook", wa()).json()["accepted"] == 1
    again = meta_post(ws, "/channels/whatsapp/webhook", wa())
    assert again.status_code == 200 and again.json()["duplicates"] == 1 and again.json()["accepted"] == 0
    assert len(ws.inbox()["messages"]) == 1


def test_two_companies_keep_their_own_messages(ws, fake, auth, make_user):
    connect(ws, account="PN1")
    zeta = second_company(ws, auth, make_user)
    z = ws.client.post("/sources/meta", json={"channel": "whatsapp", "name": "Z", "account_id": "PN2", "token": "t"}, headers=zeta)
    assert z.status_code == 201
    meta_post(ws, "/channels/whatsapp/webhook", wa("acme message", phone_id="PN1", wamid="a1"))
    meta_post(ws, "/channels/whatsapp/webhook", wa("zeta message", phone_id="PN2", wamid="z1"))
    assert [m["text"] for m in ws.inbox()["messages"]] == ["acme message"]
    assert [m["text"] for m in ws.inbox(headers=zeta)["messages"]] == ["zeta message"]


def test_a_message_with_only_a_picture_is_kept_with_a_note(ws, fake):
    connect(ws)
    payload = wa()
    payload["entry"][0]["changes"][0]["value"]["messages"][0] = {"from": "977", "id": "wamid.IMG", "timestamp": str(int(time.time())), "type": "image", "image": {"id": "m1"}}
    meta_post(ws, "/channels/whatsapp/webhook", payload)
    [m] = ws.inbox()["messages"]
    assert m["text"] == "(image sent without text)" and m["extra"]["attachments"] == "image"


def test_a_picture_with_a_caption_keeps_the_caption(ws, fake):
    connect(ws)
    meta_post(ws, "/channels/whatsapp/webhook", fx.WHATSAPP_IMAGE)
    [m] = ws.inbox(days=60)["messages"]
    assert m["text"] == "yo product damaged cha" and m["extra"]["attachments"] == "image"


def test_delivery_receipts_are_not_conversations(ws, fake):
    connect(ws)
    r = meta_post(ws, "/channels/whatsapp/webhook", fx.WHATSAPP_STATUS_ONLY)
    assert r.json()["received"] == 0 and ws.inbox()["messages"] == []


def test_a_page_covers_messenger_chats_and_comments(ws, fake):
    connect(ws, "facebook_page", "PAGE1")
    r = meta_post(ws, "/channels/messenger/webhook", fx.MESSENGER_DM)
    assert r.json()["accepted"] == 1  # the echo of our own reply is not counted
    r = meta_post(ws, "/channels/messenger/webhook", fx.FACEBOOK_COMMENT)
    assert r.json()["accepted"] == 1
    by_channel = {m["channel"]: m for m in ws.inbox(days=60)["messages"]}
    assert by_channel["Messenger"]["kind"] == "dm" and by_channel["Facebook"]["kind"] == "comment"
    assert by_channel["Facebook"]["category"] == "Fraud-Safety" and by_channel["Facebook"]["urgency"] == "Critical" and by_channel["Facebook"]["fraud"] == "flagged"
    assert by_channel["Facebook"]["extra"]["post_id"] == "P1"


def test_instagram_messages_and_comments(ws, fake):
    connect(ws, "instagram", "IG1")
    assert meta_post(ws, "/channels/instagram/webhook", fx.INSTAGRAM_DM).json()["accepted"] == 1
    assert meta_post(ws, "/channels/instagram/webhook", fx.INSTAGRAM_COMMENT).json()["accepted"] == 1
    kinds = {(m["channel"], m["kind"]) for m in ws.inbox(days=60)["messages"]}
    assert kinds == {("Instagram", "dm"), ("Instagram", "comment")}


def test_a_storage_failure_asks_meta_to_retry_and_the_retry_works(ws, fake, monkeypatch):
    from app.routers import channels as channels_router

    connect(ws)
    real = channels_router.ingest

    def broken(*a, **k):
        raise RuntimeError("database hiccup")
    monkeypatch.setattr(channels_router, "ingest", broken)
    r = meta_post(ws, "/channels/whatsapp/webhook", wa())
    assert r.status_code == 500 and code(r) == "storage_failed"
    monkeypatch.setattr(channels_router, "ingest", real)
    assert meta_post(ws, "/channels/whatsapp/webhook", wa()).json()["accepted"] == 1
    assert len(ws.inbox()["messages"]) == 1


def test_a_whole_batch_is_stored_and_numbered_in_order(ws, fake):
    connect(ws)
    payload = wa("first", wamid="w1")
    second = wa("second", wamid="w2")["entry"][0]["changes"][0]
    payload["entry"][0]["changes"].append(second)
    assert meta_post(ws, "/channels/whatsapp/webhook", payload).json()["accepted"] == 2
    assert sorted(m["id"] for m in ws.inbox()["messages"]) == ["MSG-1001", "MSG-1002"]


def test_tiktok_events_are_accepted_with_the_provisional_signature(ws, fake):
    sql("insert into channel_connections (id, company_id, channel, account_id, name) values ('tt_1', :c, 'tiktok', 'TT1', 'TikTok')", c=ws.company_id)
    payload = {"data": {"message_id": "t1", "business_account_id": "TT1", "text": "order aayena", "sender": {"open_id": "o1", "display_name": "Mina"}, "create_time": int(time.time())}}
    raw = json.dumps(payload).encode()
    t = str(int(time.time()))
    import hmac, hashlib
    s = hmac.new(TT_SECRET.encode(), f"{t}.".encode() + raw, hashlib.sha256).hexdigest()
    r = ws.client.post("/channels/tiktok/webhook", content=raw, headers={"TikTok-Signature": f"t={t},s={s}"})
    assert r.status_code == 200 and r.json()["accepted"] == 1
    assert ws.inbox()["messages"][0]["channel"] == "TikTok"
    assert ws.client.post("/channels/tiktok/webhook", content=raw, headers={"TikTok-Signature": f"t={t},s=bad"}).status_code == 403


def test_tiktok_without_a_client_secret_is_not_set_up(ws, fake, monkeypatch):
    monkeypatch.setattr(settings, "tiktok_client_secret", "")
    assert ws.client.post("/channels/tiktok/webhook", content=b"{}", headers={"TikTok-Signature": "t=1,s=2"}).status_code == 503


# =============================================================================================
#  Replying to the customer on their own platform
# =============================================================================================
def reply(ws, ref, text_="Namaste, we are checking your order.", headers=None, **extra):
    return ws.client.post(f"/inbox/messages/{ref}/reply", json={"text": text_, **extra}, headers=headers or ws.h)


def graph_sends(fake):
    return [c for c in fake.calls if c.url.path.endswith("/messages") and c.method == "POST"]


def test_a_reply_inside_the_window_goes_out_through_whatsapp_with_the_stored_token(ws, fake):
    connect(ws)
    meta_post(ws, "/channels/whatsapp/webhook", wa())
    fake.calls.clear()
    ref = ws.inbox()["messages"][0]["id"]
    r = reply(ws, ref)
    assert r.status_code == 200, r.text
    assert r.json()["delivery"] == {"status": "sent", "error": None}
    [sent] = graph_sends(fake)
    assert sent.url.path.endswith("/PN1/messages") and sent.headers["authorization"] == "Bearer page-token"
    assert fake.body() == {"messaging_product": "whatsapp", "to": "9779811111111", "type": "text", "text": {"body": "Namaste, we are checking your order."}}
    m = r.json()["message"]
    assert m["replies"][0]["delivery"] == "sent" and m["status"] == "Pending"
    assert any("to the customer's WhatsApp" in a["text"] for a in m["activity"])
    assert sql("select kind, status from outbound_events")[0] == ("reply", "delivered")


def test_a_reply_on_messenger_uses_the_page_and_the_senders_id(ws, fake):
    connect(ws, "facebook_page", "PAGE1")
    meta_post(ws, "/channels/messenger/webhook", {**fx.MESSENGER_DM, "entry": [{**fx.MESSENGER_DM["entry"][0], "messaging": [{**fx.MESSENGER_DM["entry"][0]["messaging"][0], "timestamp": int(time.time() * 1000)}]}]})
    fake.calls.clear()
    assert reply(ws, ws.inbox()["messages"][0]["id"]).status_code == 200
    assert fake.calls[-1].url.path.endswith("/PAGE1/messages")
    assert fake.body() == {"recipient": {"id": "PSID1"}, "messaging_type": "RESPONSE", "message": {"text": "Namaste, we are checking your order."}}


def test_after_24_hours_nothing_is_sent_and_nothing_is_saved(ws, fake):
    connect(ws)
    meta_post(ws, "/channels/whatsapp/webhook", wa(age_hours=26))
    fake.calls.clear()
    ref = ws.inbox()["messages"][0]["id"]
    r = reply(ws, ref)
    assert r.status_code == 409 and code(r) == "window_closed"
    assert graph_sends(fake) == []
    m = ws.by_ref(ref)
    assert m["replies"] == [] and m["status"] == "New"
    assert any("Reply NOT sent" in a["text"] for a in m["activity"])


def test_a_newer_message_from_the_same_customer_reopens_the_window(ws, fake):
    connect(ws)
    meta_post(ws, "/channels/whatsapp/webhook", wa(age_hours=26, wamid="old"))
    meta_post(ws, "/channels/whatsapp/webhook", wa("still waiting", age_hours=1, wamid="new"))
    ref = [m for m in ws.inbox()["messages"] if m["text"] == "maile order gareko 3 din vayo ajhai aayena"][0]["id"]
    assert reply(ws, ref).status_code == 200  # the window is about the customer, not the message


def test_the_window_belongs_to_each_customer(ws, fake):
    connect(ws)
    meta_post(ws, "/channels/whatsapp/webhook", wa(age_hours=26, wamid="a", sender="9770000001"))
    meta_post(ws, "/channels/whatsapp/webhook", wa(age_hours=1, wamid="b", sender="9770000002"))
    by_sender = {m["customer"]["phone"]: m["id"] for m in ws.inbox()["messages"]}
    assert reply(ws, by_sender["+9770000001"]).status_code == 409
    assert reply(ws, by_sender["+9770000002"]).status_code == 200


def test_when_meta_rejects_the_token_the_channel_is_marked_and_the_reply_is_not_saved(ws, fake):
    src = connect(ws)
    meta_post(ws, "/channels/whatsapp/webhook", wa())
    fake.responder = lambda r: httpx.Response(401, json={"error": {"message": "Session has expired", "code": 190}})
    ref = ws.inbox()["messages"][0]["id"]
    r = reply(ws, ref)
    assert r.status_code == 502 and code(r) == "reply_failed" and "connect it again" in r.json()["detail"]["message"].lower()
    assert ws.by_ref(ref)["replies"] == []
    s = ws.client.get("/sources", headers=ws.h).json()["sources"][0]
    assert s["id"] == src["id"] and s["status"] == "Needs attention" and "access token" in s["statusDetail"]
    assert sql("select status from outbound_events")[0][0] == "failed"
    assert meta_post(ws, "/channels/whatsapp/webhook", wa(wamid="more")).json()["dropped"] == 1  # no point accepting while it needs attention


def test_another_meta_error_is_passed_on_in_plain_words(ws, fake):
    connect(ws)
    meta_post(ws, "/channels/whatsapp/webhook", wa())
    fake.responder = lambda r: httpx.Response(400, json={"error": {"message": "Recipient phone number not in allowed list", "code": 131030}})
    r = reply(ws, ws.inbox()["messages"][0]["id"])
    assert r.status_code == 502 and "Recipient phone number not in allowed list" in r.json()["detail"]["message"]
    assert ws.client.get("/sources", headers=ws.h).json()["sources"][0]["status"] == "Connected"


def test_when_meta_is_unreachable_the_reply_fails_without_changing_anything(ws, fake):
    connect(ws)
    meta_post(ws, "/channels/whatsapp/webhook", wa())

    def boom(request):
        raise httpx.ReadTimeout("slow")
    fake.responder = boom
    ref = ws.inbox()["messages"][0]["id"]
    r = reply(ws, ref)
    assert r.status_code == 502 and "Could not reach" in r.json()["detail"]["message"]
    assert ws.by_ref(ref)["replies"] == [] and ws.by_ref(ref)["status"] == "New"


def test_a_changed_secret_key_makes_the_channel_ask_to_be_connected_again(ws, fake, monkeypatch):
    connect(ws)
    meta_post(ws, "/channels/whatsapp/webhook", wa())
    monkeypatch.setattr(settings, "secret_key", Fernet.generate_key().decode())
    r = reply(ws, ws.inbox()["messages"][0]["id"])
    assert r.status_code == 502 and "connected again" in r.json()["detail"]["message"]
    assert ws.client.get("/sources", headers=ws.h).json()["sources"][0]["status"] == "Needs attention"


def test_comments_and_the_apps_own_messages_are_only_recorded(ws, fake):
    connect(ws, "facebook_page", "PAGE1")
    meta_post(ws, "/channels/messenger/webhook", fx.FACEBOOK_COMMENT)
    comment = ws.inbox(days=60)["messages"][0]["id"]
    fake.calls.clear()
    r = reply(ws, comment)
    assert r.status_code == 200 and r.json()["delivery"]["status"] == "internal" and graph_sends(fake) == []
    ws.send("maile order gareko tara aayena")
    newest = ws.inbox()["messages"][0]["id"]
    assert reply(ws, newest).json()["delivery"]["status"] == "internal" and graph_sends(fake) == []


def test_bulk_reply_sends_to_each_connected_customer_and_skips_closed_windows(ws, fake):
    connect(ws)
    meta_post(ws, "/channels/whatsapp/webhook", wa(wamid="a", sender="9770000001", age_hours=1))
    meta_post(ws, "/channels/whatsapp/webhook", wa(wamid="b", sender="9770000002", age_hours=30))
    refs = [m["id"] for m in ws.inbox()["messages"]]
    fake.calls.clear()
    r = ws.client.post("/inbox/messages/bulk-reply", json={"ids": refs, "issue_id": "late-window"}, headers=ws.h)
    assert r.status_code == 200, r.text
    results = {x["id"]: x for x in r.json()["results"]}
    assert sorted(x["delivery"] for x in results.values()) == ["sent", "window_closed"]
    assert len(graph_sends(fake)) == 1


# =============================================================================================
#  Partner API (a company like Daraz sends us its customer messages)
# =============================================================================================
def make_partner(ws, headers=None, **body):
    r = ws.client.post("/enterprise/connections", json={"name": "Daraz sandbox", **body}, headers=headers or ws.h)
    assert r.status_code == 201, r.text
    return r.json()


def bearer(p):
    return {"Authorization": f"Bearer {p['apiKey']}"}


def signed(p, payload, secret=None, ts=None, tamper=False):
    raw = json.dumps(payload).encode()
    ts = str(ts if ts is not None else int(time.time()))
    sig = sign_enterprise(secret or p["signingSecret"], ts, raw)
    if tamper:
        raw = raw.replace(b"order", b"ordeR")
    return {"content": raw, "headers": {"X-Sajilo-Timestamp": ts, "X-Sajilo-Signature": sig, "Content-Type": "application/json"}}


EVENT = {"id": "m-1", "text": "maile order gareko 3 din vayo ajhai aayena", "channel": "daraz_chat",
         "customer": {"id": "c-1", "name": "Sita Rai", "phone": "9801234567"},
         "context": {"order": {"id": "ORD-9", "status": "Shipped", "amount": 1800}, "extra": {"campaign": "11.11"}}}


def test_creating_a_partner_connection_shows_the_key_and_secret_once(ws, fake):
    p = make_partner(ws, env="sandbox")
    assert p["apiKey"].startswith("sk_test_") and p["signingSecret"].startswith("whsec_")
    assert p["endpoint"] == f"https://api.test/v1/classify/{p['id']}" and p["status"] == "Connected" and p["authMode"] == "bearer" and p["env"] == "sandbox"
    listed = ws.client.get("/enterprise/connections", headers=ws.h).json()["connections"]
    assert listed[0]["apiKeyHint"] == p["apiKeyHint"] and listed[0]["hasSigningSecret"] is True
    assert p["apiKey"] not in json.dumps(listed) and p["signingSecret"] not in json.dumps(listed)
    row = sql("select api_key_hash, secrets_enc, api_key_hint from channel_connections where id = :i", i=p["id"])[0]
    assert p["apiKey"] not in "".join(row) and p["signingSecret"] not in "".join(row)
    assert make_partner(ws, env="live")["apiKey"].startswith("sk_live_")


def test_a_partner_message_is_classified_stored_and_answered(ws, fake):
    p = make_partner(ws)
    r = ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p))
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["id"] == "m-1" and out["duplicate"] is False
    res = out["result"]
    assert res["ref"] == "MSG-1001" and res["category"] == "Delivery" and res["urgency"] in ("Low", "Medium", "High", "Critical")
    assert set(res) == {"ref", "category", "supportCategory", "urgency", "team", "confidence", "needsReview", "safetyOverride", "issue"}
    [m] = ws.inbox()["messages"]
    assert m["channel"] == "Marketplace API" and m["customer"]["name"] == "Sita Rai" and m["customer"]["id"] == "c-1"
    assert m["order"]["id"] == "ORD-9" and m["order"]["amount"] == 1800 and m["extra"]["campaign"] == "11.11" and m["extra"]["sourceChannel"] == "daraz_chat"
    assert any("partner event m-1" in a["text"] for a in m["activity"])


def test_sending_the_same_event_again_changes_nothing(ws, fake):
    p = make_partner(ws)
    first = ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p)).json()
    again = ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p)).json()
    assert again["duplicate"] is True and again["result"] == first["result"]
    assert len(ws.inbox()["messages"]) == 1


def test_a_fraud_message_from_a_partner_is_critical_whatever_the_partner_says(ws, fake):
    p = make_partner(ws)
    r = ws.client.post(f"/v1/classify/{p['id']}", json={"id": "s1", "text": "someone hacked my account and stole my money"}, headers=bearer(p)).json()
    assert r["result"]["urgency"] == "Critical" and r["result"]["category"] == "Fraud-Safety" and r["result"]["safetyOverride"] is True


def test_a_partner_cannot_stuff_the_database_through_context(ws, fake):
    p = make_partner(ws)
    event = {"id": "big", "text": "hello", "context": {"extra": {f"k{i}": "x" * 5000 for i in range(50)}, "junk": "y" * 100000, "order": {"id": "o" * 5000, "evil": "z"}}}
    assert ws.client.post(f"/v1/classify/{p['id']}", json=event, headers=bearer(p)).status_code == 200
    m = ws.inbox()["messages"][0]
    assert len(m["extra"]) <= 21 and all(len(str(v)) <= 200 for v in m["extra"].values())
    assert len(m["order"]["id"]) <= 200 and "evil" not in m["order"] and "junk" not in json.dumps(m)


def test_the_wrong_key_or_no_key_is_refused(ws, fake):
    p = make_partner(ws)
    url = f"/v1/classify/{p['id']}"
    for headers in ({}, {"Authorization": "Bearer sk_test_wrong"}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer "}):
        r = ws.client.post(url, json=EVENT, headers=headers)
        assert r.status_code == 401 and code(r) == "bad_api_key"
    assert ws.inbox()["messages"] == []


def test_an_unknown_address_is_a_404_and_a_users_session_is_not_a_partner_key(ws, fake):
    assert ws.client.post("/v1/classify/wh_nope", json=EVENT, headers={"Authorization": "Bearer x"}).status_code == 404
    src = connect(ws)  # a WhatsApp connection is not a partner endpoint
    assert ws.client.post(f"/v1/classify/{src['id']}", json=EVENT, headers={"Authorization": "Bearer x"}).status_code == 404
    p = make_partner(ws)
    assert ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=ws.h).status_code == 401


def test_a_signed_request_is_accepted_and_a_tampered_or_old_one_is_not(ws, fake):
    p = make_partner(ws, auth_mode="signed")
    url = f"/v1/classify/{p['id']}"
    assert ws.client.post(url, **signed(p, EVENT)).status_code == 200
    assert code(ws.client.post(url, **signed(p, {**EVENT, "id": "m-2"}, tamper=True))) == "bad_signature"
    assert code(ws.client.post(url, **signed(p, {**EVENT, "id": "m-3"}, ts=int(time.time()) - 3600))) == "stale_timestamp"
    assert code(ws.client.post(url, **signed(p, {**EVENT, "id": "m-4"}, secret="whsec_other"))) == "bad_signature"
    r = ws.client.post(url, json=EVENT, headers=bearer(p))
    assert r.status_code == 401 and code(r) == "signature_required"
    assert len(ws.inbox()["messages"]) == 1


def test_a_connection_in_key_mode_also_accepts_a_valid_signature(ws, fake):
    p = make_partner(ws, auth_mode="bearer")
    assert ws.client.post(f"/v1/classify/{p['id']}", **signed(p, EVENT)).status_code == 200


def test_switching_a_connection_to_signed_mode_takes_effect_at_once(ws, fake):
    p = make_partner(ws)
    ws.client.patch(f"/enterprise/connections/{p['id']}", json={"auth_mode": "signed"}, headers=ws.h)
    assert ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p)).status_code == 401


def test_a_batch_returns_one_result_per_event(ws, fake):
    p = make_partner(ws)
    events = [{"id": f"b{i}", "text": "order aayena"} for i in range(3)] + [{"id": "b0", "text": "order aayena"}]
    r = ws.client.post(f"/v1/classify/{p['id']}", json={"events": events}, headers=bearer(p))
    assert r.status_code == 200
    results = r.json()["results"]
    assert [x["id"] for x in results] == ["b0", "b1", "b2", "b0"] and [x["duplicate"] for x in results] == [False, False, False, True]
    assert len(ws.inbox()["messages"]) == 3


@pytest.mark.parametrize("body,expected", [
    (b"not json", "invalid_json"),
    (b'{"id":"x"}', "invalid_event"),
    (b'{"id":"x","text":""}', "invalid_event"),
    (b'{"id":"","text":"hi"}', "invalid_event"),
    (b'{"id":"x","text":"hi","sent_at":"yesterday-ish"}', "invalid_event"),
    (b'{"events":[]}', "invalid_batch"),
    (b'{"events":"nope"}', "invalid_batch"),
    (b'{"events":[{"id":"a","text":"ok"},{"id":"b"}]}', "invalid_event"),
    (json.dumps({"events": [{"id": str(i), "text": "x"} for i in range(101)]}).encode(), "invalid_batch"),
])
def test_bad_partner_bodies_get_a_precise_400(ws, fake, body, expected):
    p = make_partner(ws)
    r = ws.client.post(f"/v1/classify/{p['id']}", content=body, headers={**bearer(p), "Content-Type": "application/json"})
    assert r.status_code == 400 and code(r) == expected
    assert ws.inbox()["messages"] == []


def test_the_batch_error_names_the_event_that_is_wrong(ws, fake):
    p = make_partner(ws)
    r = ws.client.post(f"/v1/classify/{p['id']}", json={"events": [{"id": "a", "text": "ok"}, {"id": "b"}]}, headers=bearer(p))
    assert "events[1].text" in r.json()["detail"]["message"]


def test_a_paused_connection_answers_a_partner_who_has_the_key_but_not_a_stranger(ws, fake):
    p = make_partner(ws)
    ws.client.patch(f"/enterprise/connections/{p['id']}", json={"status": "Paused"}, headers=ws.h)
    r = ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p))
    assert r.status_code == 403 and code(r) == "connection_paused"
    assert ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers={"Authorization": "Bearer nope"}).status_code == 401
    ws.client.patch(f"/enterprise/connections/{p['id']}", json={"status": "Connected"}, headers=ws.h)
    assert ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p)).status_code == 200


def test_regenerating_the_key_stops_the_old_one_at_once(ws, fake):
    p = make_partner(ws)
    new = ws.client.post(f"/enterprise/connections/{p['id']}/regenerate-key", headers=ws.h).json()
    assert new["apiKey"] != p["apiKey"] and new["apiKeyHint"].startswith("…")
    assert ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p)).status_code == 401
    assert ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers={"Authorization": f"Bearer {new['apiKey']}"}).status_code == 200


def test_rotating_the_secret_keeps_the_old_one_for_a_while_and_then_not(ws, fake):
    p = make_partner(ws, auth_mode="signed")
    url = f"/v1/classify/{p['id']}"
    rot = ws.client.post(f"/enterprise/connections/{p['id']}/rotate-secret", headers=ws.h).json()
    assert rot["signingSecret"] != p["signingSecret"] and rot["oldSecretValidSeconds"] == 86400
    assert ws.client.post(url, **signed(p, {**EVENT, "id": "n1"}, secret=rot["signingSecret"])).status_code == 200
    assert ws.client.post(url, **signed(p, {**EVENT, "id": "n2"})).status_code == 200  # the old one still works for a day

    stored = json.loads(secretbox.unseal(sql("select secrets_enc from channel_connections where id = :i", i=p["id"])[0][0]))
    assert [s["secret"] for s in stored] == [rot["signingSecret"], p["signingSecret"]]
    assert stored[0]["expires_at"] is None and 86300 < stored[1]["expires_at"] - time.time() <= 86400
    stored[1]["expires_at"] = time.time() - 5  # a day has passed
    sql("update channel_connections set secrets_enc = :v where id = :i", v=secretbox.seal(json.dumps(stored)), i=p["id"])
    assert code(ws.client.post(url, **signed(p, {**EVENT, "id": "n3"}))) == "bad_signature"
    assert ws.client.post(url, **signed(p, {**EVENT, "id": "n4"}, secret=rot["signingSecret"])).status_code == 200


def test_editing_a_connection(ws, fake):
    p = make_partner(ws)
    r = ws.client.patch(f"/enterprise/connections/{p['id']}", json={"name": "  Daraz   live ", "callback_url": "https://partner.example/hook"}, headers=ws.h).json()
    assert r["name"] == "Daraz live" and r["callbackUrl"] == "https://partner.example/hook"
    cleared = ws.client.patch(f"/enterprise/connections/{p['id']}", json={"callback_url": None}, headers=ws.h).json()
    assert cleared["callbackUrl"] is None
    untouched = ws.client.patch(f"/enterprise/connections/{p['id']}", json={"name": "Renamed"}, headers=ws.h).json()
    assert untouched["callbackUrl"] is None
    assert any(e["action"] == "Changed a partner connection" for e in ws.client.get("/audit", params={"type": "security"}, headers=ws.h).json()["entries"])


@pytest.mark.parametrize("url", ["http://partner.example/hook", "https://127.0.0.1/hook", "https://10.0.0.8/x", "https://169.254.169.254/", "https://localhost/hook", "https://user:pw@partner.example/h"])
def test_a_callback_address_that_could_reach_our_own_network_is_refused(ws, fake, url):
    r = ws.client.post("/enterprise/connections", json={"name": "X", "callback_url": url}, headers=ws.h)
    assert r.status_code == 422 and code(r) == "invalid_callback_url"
    p = make_partner(ws)
    assert ws.client.patch(f"/enterprise/connections/{p['id']}", json={"callback_url": url}, headers=ws.h).status_code == 422


def test_a_partner_connection_needs_a_secret_key_and_a_sensible_name(ws, fake, monkeypatch):
    assert ws.client.post("/enterprise/connections", json={"name": "   "}, headers=ws.h).status_code == 422
    assert ws.client.post("/enterprise/connections", json={"name": "X", "env": "staging"}, headers=ws.h).status_code == 422
    monkeypatch.setattr(settings, "secret_key", "")
    assert ws.client.post("/enterprise/connections", json={"name": "X"}, headers=ws.h).status_code == 503


def test_a_workspace_has_a_limited_number_of_partner_connections(ws, fake):
    for i in range(20):
        make_partner(ws, name=f"P{i}")
    r = ws.client.post("/enterprise/connections", json={"name": "one too many"}, headers=ws.h)
    assert r.status_code == 409 and code(r) == "too_many"


def test_only_admins_manage_partner_connections(ws, fake):
    p = make_partner(ws)
    for role in ("manager", "agent", "viewer"):
        _, h = ws.member(role, f"{role}@acme.com")
        assert ws.client.get("/enterprise/connections", headers=h).status_code == 403
        assert ws.client.post("/enterprise/connections", json={"name": "X"}, headers=h).status_code == 403
        assert ws.client.patch(f"/enterprise/connections/{p['id']}", json={"status": "Paused"}, headers=h).status_code == 403
        assert ws.client.post(f"/enterprise/connections/{p['id']}/regenerate-key", headers=h).status_code == 403
        assert ws.client.post(f"/enterprise/connections/{p['id']}/rotate-secret", headers=h).status_code == 403
        assert ws.client.delete(f"/enterprise/connections/{p['id']}", headers=h).status_code == 403
        assert ws.client.post(f"/enterprise/connections/{p['id']}/test", json={"text": "x"}, headers=h).status_code == 403


def test_one_company_cannot_use_or_see_anothers_partner_connection(ws, fake, auth, make_user):
    p = make_partner(ws)
    zeta = second_company(ws, auth, make_user)
    assert ws.client.get("/enterprise/connections", headers=zeta).json()["connections"] == []
    assert ws.client.patch(f"/enterprise/connections/{p['id']}", json={"status": "Paused"}, headers=zeta).status_code == 404
    assert ws.client.post(f"/enterprise/connections/{p['id']}/regenerate-key", headers=zeta).status_code == 404
    assert ws.client.delete(f"/enterprise/connections/{p['id']}", headers=zeta).status_code == 404
    assert ws.client.post(f"/enterprise/connections/{p['id']}/test", json={"text": "x"}, headers=zeta).status_code == 404
    # a channel connection is not reachable through the partner routes, and the other way round
    src = connect(ws)
    assert ws.client.patch(f"/enterprise/connections/{src['id']}", json={"status": "Paused"}, headers=ws.h).status_code == 404
    assert ws.client.patch(f"/sources/{p['id']}", json={"status": "Paused"}, headers=ws.h).status_code == 404


def test_removing_a_partner_connection_keeps_its_messages_and_closes_the_endpoint(ws, fake):
    p = make_partner(ws)
    ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p))
    assert ws.client.delete(f"/enterprise/connections/{p['id']}", headers=ws.h).status_code == 204
    assert ws.client.post(f"/v1/classify/{p['id']}", json={**EVENT, "id": "x"}, headers=bearer(p)).status_code == 404
    assert len(ws.inbox()["messages"]) == 1
    assert sql("select source_connection_id from messages")[0][0] is None


def test_the_test_button_runs_the_real_pipeline_without_the_partner(ws, fake):
    p = make_partner(ws)
    r = ws.client.post(f"/enterprise/connections/{p['id']}/test", json={"text": "refund kahile aaucha?", "customer_name": "Tester"}, headers=ws.h)
    assert r.status_code == 201, r.text
    m = r.json()
    assert m["channel"] == "Marketplace API" and m["customer"]["name"] == "Tester" and m["category"] == "Refund"
    assert any("test message from Settings" in a["text"] for a in m["activity"])
    assert len(ws.inbox()["messages"]) == 1


# ---- callbacks to the partner's own server ------------------------------------------------------------
def callbacks(fake):
    return [c for c in fake.calls if c.url.host == "partner.example"]


def test_the_result_is_posted_to_the_partners_server_with_a_signature_they_can_check(ws, fake):
    p = make_partner(ws, callback_url="https://partner.example/hook")
    r = ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p)).json()
    [call] = callbacks(fake)
    assert call.url.path == "/hook" and call.method == "POST"
    from app.channels.security import verify_enterprise
    assert verify_enterprise([p["signingSecret"]], call.headers["x-sajilo-timestamp"], call.headers["x-sajilo-signature"], call.content) is None
    body = json.loads(call.content)
    assert body["id"] == "m-1" and body["result"] == r["result"] and call.headers["idempotency-key"] == "m-1"
    assert sql("select kind, status, attempts from outbound_events")[0] == ("callback", "delivered", 1)


def test_a_repeat_event_does_not_trigger_a_second_callback(ws, fake):
    p = make_partner(ws, callback_url="https://partner.example/hook")
    ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p))
    ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p))
    assert len(callbacks(fake)) == 1


def test_callbacks_are_retried_when_their_server_is_down_and_stop_on_a_rejection(ws, fake):
    p = make_partner(ws, callback_url="https://partner.example/hook")
    codes = iter([503, 500, 200])
    fake.responder = lambda r: httpx.Response(next(codes))
    ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p))
    assert len(callbacks(fake)) == 3 and fake.sleeps == [1, 2]
    assert sql("select status, attempts from outbound_events")[0] == ("delivered", 3)

    fake.calls.clear()
    fake.responder = lambda r: httpx.Response(400)
    ws.client.post(f"/v1/classify/{p['id']}", json={**EVENT, "id": "m-2"}, headers=bearer(p))
    assert len(callbacks(fake)) == 1
    assert sql("select status, error from outbound_events order by created_at desc limit 1")[0] == ("failed", "your server answered 400")


def test_a_partner_server_that_never_answers_ends_as_a_failed_event_not_an_error_to_the_partner(ws, fake):
    p = make_partner(ws, callback_url="https://partner.example/hook")

    def boom(request):
        raise httpx.ConnectError("refused")
    fake.responder = boom
    r = ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p))
    assert r.status_code == 200  # the message was stored; only the callback failed
    assert len(callbacks(fake)) == 3 and fake.sleeps == [1, 2]  # three attempts, all refused
    status, error = sql("select status, error from outbound_events")[0]
    assert status == "failed" and "could not connect" in error


def test_a_redirect_is_never_followed_and_counts_as_a_failure(ws, fake):
    p = make_partner(ws, callback_url="https://partner.example/hook")
    fake.responder = lambda r: httpx.Response(302, headers={"Location": "http://169.254.169.254/"})
    ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p))
    assert len(fake.calls) == 1 and sql("select status from outbound_events")[0][0] == "failed"


def test_a_callback_address_that_later_points_at_a_private_address_is_not_called(ws, fake, monkeypatch):
    p = make_partner(ws, callback_url="https://partner.example/hook")
    monkeypatch.setattr(urlcheck, "resolve_host", lambda h, port: ["10.0.0.9"])  # their DNS changed after we saved it
    ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p))
    assert fake.calls == []
    assert sql("select status, error from outbound_events")[0] == ("failed", "That address points at a private network.")


def test_a_connection_without_a_callback_address_makes_no_calls(ws, fake):
    p = make_partner(ws)
    ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p))
    assert fake.calls == [] and sql("select count(*) from outbound_events")[0][0] == 0


def test_both_secrets_sign_the_callback_during_a_rotation(ws, fake):
    p = make_partner(ws, callback_url="https://partner.example/hook")
    rot = ws.client.post(f"/enterprise/connections/{p['id']}/rotate-secret", headers=ws.h).json()
    ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p))
    [call] = callbacks(fake)
    from app.channels.security import verify_enterprise
    for secret in (p["signingSecret"], rot["signingSecret"]):
        assert verify_enterprise([secret], call.headers["x-sajilo-timestamp"], call.headers["x-sajilo-signature"], call.content) is None


def test_replies_to_partner_conversations_stay_inside_the_app(ws, fake):
    p = make_partner(ws, callback_url="https://partner.example/hook")
    ws.client.post(f"/v1/classify/{p['id']}", json=EVENT, headers=bearer(p))
    fake.calls.clear()
    r = reply(ws, ws.inbox()["messages"][0]["id"])
    assert r.status_code == 200 and r.json()["delivery"]["status"] == "internal" and fake.calls == []
