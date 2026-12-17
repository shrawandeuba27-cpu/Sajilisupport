"""Channel pieces that need no database: signatures, payload shapes, reply rules, address checks."""

import socket
import time
from datetime import datetime, timedelta, timezone

import pytest

from app.channels import meta, urlcheck
from app.channels.models import EnterpriseEvent
from app.channels.normalize import normalize_enterprise, normalize_meta, normalize_tiktok
from app.channels.security import (
    _hmac_hex, hash_api_key, new_api_key, sign_enterprise, sign_meta, verify_enterprise, verify_meta_signature, verify_tiktok_signature,
)
from app.services import secretbox
from app.core.config import settings
from tests import channel_fixtures as f

NOW = datetime(2026, 11, 13, 12, 0, tzinfo=timezone.utc)


# ---- signatures -----------------------------------------------------------------------------------
def test_meta_signature_roundtrip():
    raw = b'{"a":1}'
    assert verify_meta_signature(raw, sign_meta(raw, "s"), "s")


def test_meta_signature_rejects_changes_and_missing():
    raw = b'{"a":1}'
    assert not verify_meta_signature(b'{"a":2}', sign_meta(raw, "s"), "s")
    assert not verify_meta_signature(raw, sign_meta(raw, "other"), "s")
    assert not verify_meta_signature(raw, None, "s")
    assert not verify_meta_signature(raw, "sha256=", "s")
    assert not verify_meta_signature(raw, sign_meta(raw, "s"), "")


def test_meta_signature_with_non_ascii_header_does_not_crash():
    assert not verify_meta_signature(b"{}", "sha256=नेपाल", "s")


def test_enterprise_ok_and_tamper():
    raw, now = b'{"id":"1"}', 1_700_000_000
    ts = str(now)
    sig = sign_enterprise("sec", ts, raw)
    assert verify_enterprise(["sec"], ts, sig, raw, now=now) is None
    assert verify_enterprise(["sec"], ts, sig, b'{"id":"2"}', now=now) == "bad_signature"


def test_enterprise_stale_and_missing():
    raw, now = b"{}", 1_700_000_000
    ts = str(now - 301)
    assert verify_enterprise(["sec"], ts, sign_enterprise("sec", ts, raw), raw, now=now) == "stale_timestamp"
    assert verify_enterprise(["sec"], None, None, raw, now=now) == "missing_signature"
    assert verify_enterprise(["sec"], "abc", "v1=x", raw, now=now) == "bad_timestamp"
    assert verify_enterprise([], str(now), "v1=x", raw, now=now) == "bad_signature"


def test_enterprise_timestamp_is_part_of_the_signature():
    raw, now = b"{}", 1_700_000_000
    sig = sign_enterprise("sec", str(now), raw)
    assert verify_enterprise(["sec"], str(now + 10), sig, raw, now=now) == "bad_signature"


def test_enterprise_accepts_old_or_new_secret_during_rotation():
    raw, now = b"{}", 1_700_000_000
    ts = str(now)
    old, new = sign_enterprise("old", ts, raw), sign_enterprise("new", ts, raw)
    assert verify_enterprise(["new", "old"], ts, old, raw, now=now) is None
    assert verify_enterprise(["new", "old"], ts, new, raw, now=now) is None
    assert verify_enterprise(["new", "old"], ts, f"{old}, {new}", raw, now=now) is None
    assert verify_enterprise(["new"], ts, old, raw, now=now) == "bad_signature"


def test_tiktok_provisional_scheme():
    raw, t = b'{"x":1}', int(time.time())
    s = _hmac_hex("tt", f"{t}.".encode() + raw)
    assert verify_tiktok_signature(raw, f"t={t},s={s}", "tt")
    assert not verify_tiktok_signature(raw, f"t={t},s={s}", "wrong")
    assert not verify_tiktok_signature(raw, f"t={t - 1000},s={s}", "tt")
    assert not verify_tiktok_signature(raw, "garbage", "tt")


def test_api_keys_are_random_hashed_and_hinted():
    k1, h1, hint1 = new_api_key("test")
    k2, _, _ = new_api_key("test")
    assert k1.startswith("sk_test_") and k1 != k2 and h1 == hash_api_key(k1) and hint1 == "…" + k1[-4:] and k1 not in h1


# ---- payload shapes ---------------------------------------------------------------------------------
def test_whatsapp_text():
    [m] = normalize_meta(f.WHATSAPP_TEXT)
    assert (m.channel, m.account_id, m.external_id) == ("whatsapp", "PN1", "wamid.AAA")
    assert m.text == "order aayena 6 din vaisakyo"
    assert m.sender.name == "Sita Rai" and m.sender.phone == "+9779811111111"
    assert m.sent_at.year == 2025


def test_whatsapp_delivery_receipts_are_ignored():
    assert normalize_meta(f.WHATSAPP_STATUS_ONLY) == []


def test_whatsapp_image_keeps_caption_and_type():
    [m] = normalize_meta(f.WHATSAPP_IMAGE)
    assert m.text == "yo product damaged cha" and m.attachments == ["image"]


def test_a_whatsapp_message_without_an_id_is_skipped_not_a_crash():
    payload = {"object": "whatsapp_business_account", "entry": [{"changes": [{"field": "messages", "value": {
        "metadata": {"phone_number_id": "PN1"}, "messages": [{"from": "977", "type": "text", "text": {"body": "hi"}}]}}]}]}
    assert normalize_meta(payload) == []


def test_messenger_skips_echo():
    msgs = normalize_meta(f.MESSENGER_DM)
    assert [m.external_id for m in msgs] == ["m_AAA"]
    assert msgs[0].channel == "messenger" and msgs[0].account_id == "PAGE1" and msgs[0].sender.id == "PSID1"


def test_facebook_comments_skip_own_replies_and_non_comments():
    msgs = normalize_meta(f.FACEBOOK_COMMENT)
    assert [m.external_id for m in msgs] == ["C1"]
    assert msgs[0].channel == "facebook" and msgs[0].kind == "comment"


def test_instagram_dm_and_comment():
    [dm] = normalize_meta(f.INSTAGRAM_DM)
    assert dm.channel == "instagram" and dm.kind == "dm" and dm.attachments == ["image"]
    [c] = normalize_meta(f.INSTAGRAM_COMMENT)
    assert c.kind == "comment" and c.sender.name == "hari.n" and c.context["media_id"] == "MEDIA1"


def test_unknown_object_gives_nothing():
    assert normalize_meta({"object": "user"}) == []
    assert normalize_meta({}) == []


def test_tiktok_provisional_shape():
    [m] = normalize_tiktok({"data": {"message_id": "t1", "business_account_id": "TT1", "text": "hi",
                                    "sender": {"open_id": "o1", "display_name": "Mina"}, "create_time": 1763000000}})
    assert (m.channel, m.account_id, m.sender.id, m.text) == ("tiktok", "TT1", "o1", "hi")
    assert normalize_tiktok({"data": {}}) == []


def test_enterprise_keeps_context_and_source_label():
    ev = EnterpriseEvent(id="m1", text="hello", channel="daraz_chat", customer={"id": "c1"}, context={"order_id": "ORD-1"})
    m = normalize_enterprise(ev, "wh_1")
    assert m.channel == "api" and m.account_id == "wh_1"
    assert m.context == {"order_id": "ORD-1", "source_channel": "daraz_chat"}


# ---- replying ---------------------------------------------------------------------------------------
def test_window_is_24_hours():
    assert meta.window_open(NOW - timedelta(hours=23, minutes=59), NOW)
    assert not meta.window_open(NOW - timedelta(hours=24, minutes=1), NOW)
    assert not meta.window_open(None, NOW)
    assert meta.window_open((NOW - timedelta(hours=1)).replace(tzinfo=None), NOW)


def test_reply_shapes():
    path, body = meta.build_reply("whatsapp", "PN1", "+9779811111111", "hello")
    assert path == "PN1/messages" and body["to"] == "9779811111111" and body["text"] == {"body": "hello"}
    _, body = meta.build_reply("facebook_page", "PAGE1", "PSID1", "hello")
    assert body["recipient"] == {"id": "PSID1"} and body["messaging_type"] == "RESPONSE"
    with pytest.raises(meta.MetaError):
        meta.build_reply("tiktok", "T", "u", "hi")


# ---- callback addresses ---------------------------------------------------------------------------------
@pytest.fixture
def resolves(monkeypatch):
    table = {"partner.example": ["93.184.216.34"], "internal.example": ["10.0.0.5"], "mixed.example": ["93.184.216.34", "169.254.169.254"]}

    def fake(host, port):
        if host not in table:
            raise socket.gaierror("no such host")
        return table[host]
    monkeypatch.setattr(urlcheck, "resolve_host", fake)


@pytest.mark.parametrize("url,ok", [
    ("https://partner.example/hook", True),
    ("https://partner.example:8443/hook?x=1", True),
    ("http://partner.example/hook", False),
    ("ftp://partner.example/hook", False),
    ("https://localhost/hook", False),
    ("https://127.0.0.1/hook", False),
    ("https://[::1]/hook", False),
    ("https://10.1.2.3/hook", False),
    ("https://169.254.169.254/latest/meta-data", False),
    ("https://[::ffff:10.0.0.1]/hook", False),
    ("https://internal.example/hook", False),
    ("https://mixed.example/hook", False),
    ("https://nowhere.example/hook", False),
    ("https://user:pw@partner.example/hook", False),
    ("https://", False),
    ("not a url", False),
    ("https://93.184.216.34/hook", True),
])
def test_callback_addresses_must_be_public_https(resolves, url, ok):
    assert (urlcheck.check_callback_url(url) is None) is ok


# ---- stored secrets ---------------------------------------------------------------------------------------
def test_secrets_round_trip_and_a_changed_key_is_noticed(monkeypatch):
    from cryptography.fernet import Fernet

    monkeypatch.setattr(settings, "secret_key", Fernet.generate_key().decode())
    sealed = secretbox.seal("tok-123")
    assert "tok-123" not in sealed and secretbox.unseal(sealed) == "tok-123"
    monkeypatch.setattr(settings, "secret_key", Fernet.generate_key().decode())
    with pytest.raises(secretbox.SecretUnreadable):
        secretbox.unseal(sealed)


def test_no_key_means_nothing_can_be_stored(monkeypatch):
    monkeypatch.setattr(settings, "secret_key", "")
    assert not secretbox.configured()
    with pytest.raises(secretbox.SecretsNotConfigured, match="SECRET_KEY"):
        secretbox.seal("x")
    monkeypatch.setattr(settings, "secret_key", "not-a-fernet-key")
    with pytest.raises(secretbox.SecretsNotConfigured):
        secretbox.seal("x")
