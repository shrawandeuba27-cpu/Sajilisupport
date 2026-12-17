"""The two maintenance scripts: demo data and the retention purge."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.core.config import settings
from app.core.database import SessionLocal, engine
from scripts import purge_expired as purge
from scripts import seed_demo


def sql(query, **params):
    with engine.begin() as conn:
        result = conn.execute(text(query), params)
        return result.all() if result.returns_rows else []


def age_everything(days):
    sql("alter table messages disable trigger messages_touch")
    sql("update messages set created_at = created_at - make_interval(days => :d)", d=days)
    sql("alter table messages enable trigger messages_touch")


# ---- retention purge -------------------------------------------------------------------------
def test_the_purge_only_reports_until_told_to_apply(ws):
    ws.send("maile order gareko 3 din vayo ajhai aayena")
    age_everything(120)  # the default retention is 90 days
    with SessionLocal() as db:
        report = purge.purge_expired(db, apply=False)
    assert report == [("Acme Mart", 90, 1)]
    assert sql("select count(*) from messages")[0][0] == 1  # the inbox only looks back 90 days, so count the table


def test_applying_the_purge_deletes_expired_conversations_with_their_replies_and_notes(ws):
    ws.send("maile order gareko 3 din vayo ajhai aayena")
    old_ref = ws.inbox()["messages"][0]["id"]
    ws.client.post(f"/inbox/messages/{old_ref}/reply", json={"text": "checking"}, headers=ws.h)
    ws.client.post(f"/inbox/messages/{old_ref}/notes", json={"text": "called the hub"}, headers=ws.h)
    age_everything(120)
    ws.send("refund kahile aaucha?")
    with SessionLocal() as db:
        report = purge.purge_expired(db, apply=True)
    assert report == [("Acme Mart", 90, 1)]
    assert [m["text"] for m in ws.inbox(days=365)["messages"]] == ["refund kahile aaucha?"]
    for table in ("message_replies", "message_notes"):
        assert sql(f"select count(*) from {table}")[0][0] == 0
    entry = ws.client.get("/audit", params={"type": "security"}, headers=ws.h).json()["entries"][0]
    assert entry["action"] == "Deleted expired conversations" and entry["actor"] == "System" and "1 conversations older than 90 days" in entry["detail"]
    ws.send("another")
    assert ws.inbox()["messages"][0]["id"] == "MSG-1003"  # numbers are never reused


def test_each_company_is_purged_by_its_own_retention_period(ws):
    ws.send("order late")
    age_everything(200)
    privacy = ws.client.get("/settings", headers=ws.h).json()["privacy"]
    assert ws.client.put("/settings/privacy", json={"value": {**privacy, "retentionDays": "365"}}, headers=ws.h).status_code == 200
    with SessionLocal() as db:
        assert purge.purge_expired(db, apply=True) == []
    assert len(ws.inbox(days=90)["messages"]) == 0 and sql("select count(*) from messages")[0][0] == 1  # outside the inbox window, still kept


def test_nothing_to_purge_says_so(ws, capsys, monkeypatch):
    monkeypatch.setattr("sys.argv", ["purge"])
    assert purge.main() == 0
    assert "Nothing is past its retention period" in capsys.readouterr().out


# ---- demo data -----------------------------------------------------------------------------------
def test_the_demo_seed_needs_an_existing_account(database, db_clean):
    with SessionLocal() as db:
        with pytest.raises(SystemExit, match="No account"):
            seed_demo.seed(db, "nobody@example.com")


def test_the_demo_seed_fills_every_screen_and_can_be_run_again(database, db_clean, make_user, client, auth):
    user = make_user("demo@acme.com")
    with SessionLocal() as db:
        company, added = seed_demo.seed(db, "demo@acme.com")
    assert added == len(seed_demo.SAMPLES) == 24
    h = auth(user, company.id, email="demo@acme.com")
    w = client.get("/workspace", headers=h).json()
    assert w["company"]["name"] == "DemoMart" and w["me"]["role"] == "Admin"
    assert len(w["ops"]["products"]) >= 5 and w["ops"]["totals"]["orders"] > 0
    assert "scam" in w["settings"]["keywords"]["Critical"]
    inbox = client.get("/inbox/messages", params={"days": 30}, headers=h).json()["messages"]
    assert len(inbox) == 24
    assert {"WhatsApp", "Messenger", "Instagram", "Facebook", "Marketplace API", "Storefront widget"} <= {m["channel"] for m in inbox}
    fraud = [m for m in inbox if m["fraud"] == "flagged"]
    assert fraud and all(m["urgency"] == "Critical" for m in fraud)
    assert min(m["createdAt"] for m in inbox) < max(m["createdAt"] for m in inbox)
    assert any(m["order"]["id"] == "DM-48211" and m["product"]["sku"] == "KET-240" for m in inbox)

    with SessionLocal() as db:
        again, added_again = seed_demo.seed(db, "demo@acme.com")
    assert again.id == company.id and added_again == 0
    assert len(client.get("/inbox/messages", params={"days": 30}, headers=h).json()["messages"]) == 24
    with SessionLocal() as db:
        _, extra = seed_demo.seed(db, "demo@acme.com", more=True)
    assert extra == 24


def test_the_demo_seed_refuses_production(monkeypatch, capsys):
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr("sys.argv", ["seed", "--email", "a@b.c"])
    assert seed_demo.main() == 1
    assert "Refusing" in capsys.readouterr().out
