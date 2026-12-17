"""The API end to end, against a real Postgres that has our migration applied."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine
from app.main import app


def onboard(client, auth, make_user, company_name="Acme Store", email=None):
    """A user who signs up and creates a company. Returns (user_id, company_id)."""
    user = make_user(email)
    response = client.post("/companies", json={"name": company_name}, headers=auth(user))
    assert response.status_code == 201, response.text
    return user, uuid.UUID(response.json()["id"])


# ---- who is calling ---------------------------------------------------------------------

def test_health_needs_no_login(client):
    body = client.get("/health").json()
    assert body == {"status": "ok", "classifier": "keyword_stub"}


@pytest.mark.parametrize("method,path", [("get", "/me"), ("get", "/messages"), ("post", "/classify"), ("post", "/companies"), ("post", "/messages/correct")])
def test_every_data_route_needs_a_login(client, method, path):
    response = getattr(client, method)(path, **({"json": {}} if method == "post" else {}))
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "missing_token"


def test_expired_token_has_its_own_code(client, auth, make_user):
    response = client.get("/me", headers=auth(make_user(), expires_in=-120))
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "token_expired"


def test_anonymous_supabase_users_are_refused(client, auth, make_user):
    response = client.get("/me", headers=auth(make_user(), is_anonymous=True))
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "anonymous_not_allowed"


def test_token_for_a_deleted_user_cannot_create_a_company(client, auth):
    response = client.post("/companies", json={"name": "Ghost"}, headers=auth(uuid.uuid4()))
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "user_not_found"


# ---- onboarding -------------------------------------------------------------------------

def test_new_user_has_no_company_until_one_is_created(client, auth, make_user):
    user = make_user("owner@acme.com")

    me = client.get("/me", headers=auth(user, email="owner@acme.com")).json()
    assert me["user"] == {"id": str(user), "email": "owner@acme.com"}
    assert me["companies"] == []

    blocked = client.post("/classify", json={"text": "hello"}, headers=auth(user))
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "no_company"

    created = client.post("/companies", json={"name": "  Acme   Store "}, headers=auth(user))
    assert created.status_code == 201
    assert created.json()["name"] == "Acme Store"
    assert created.json()["slug"] == "acme-store"
    assert created.json()["role"] == "owner"

    assert client.get("/me", headers=auth(user)).json()["companies"][0]["slug"] == "acme-store"
    assert client.post("/classify", json={"text": "hello"}, headers=auth(user)).status_code == 200


def test_two_companies_with_the_same_name_get_different_slugs(client, auth, make_user):
    first = client.post("/companies", json={"name": "Daraz"}, headers=auth(make_user())).json()
    second = client.post("/companies", json={"name": "Daraz"}, headers=auth(make_user())).json()
    assert first["slug"] == "daraz"
    assert second["slug"].startswith("daraz-") and second["slug"] != first["slug"]


def test_company_name_validation(client, auth, make_user):
    headers = auth(make_user())
    assert client.post("/companies", json={"name": "   "}, headers=headers).status_code == 422
    assert client.post("/companies", json={"name": "x" * 121}, headers=headers).status_code == 422
    assert client.post("/companies", json={"name": "bad\u0000name"}, headers=headers).status_code == 422


# ---- classify and list ------------------------------------------------------------------

def test_classify_stores_the_message_for_the_callers_company(client, auth, make_user):
    user, company = onboard(client, auth, make_user)
    raw = "  Maile order gareko 3 din vayo AJHAI aayena  "

    response = client.post("/classify", json={"text": raw}, headers=auth(user))
    assert response.status_code == 200
    body = response.json()
    assert body["message_id"] == body["id"]
    assert body["predicted_category"] == "delivery_delay"
    assert body["routed_team"] == "Delivery"
    assert body["safety_override_triggered"] is False
    assert body["raw_text"] == raw  # stored exactly as sent
    assert body["clean_text"] == "maile order gareko 3 din vayo ajhai aayena"

    with engine.connect() as conn:
        row = conn.execute(text("select company_id, predicted_category, predicted_urgency from messages")).one()
    assert (row.company_id, row.predicted_category, row.predicted_urgency) == (company, "delivery_delay", "medium")


def test_safety_override_forces_critical_fraud_alert(client, auth, make_user):
    user, _ = onboard(client, auth, make_user)
    body = client.post("/classify", json={"text": "kasaile mero account hacked garyo, paisa gayo"}, headers=auth(user)).json()
    assert body["safety_override_triggered"] is True
    assert body["predicted_category"] == "fraud_alert"
    assert body["predicted_urgency"] == "critical"
    assert body["routed_team"] == "Security"


@pytest.mark.parametrize("payload", [{"text": ""}, {"text": "   \n"}, {"text": "a" * 5001}, {"text": "null\u0000byte"}, {}, {"text": 5}])
def test_classify_rejects_bad_input(client, auth, make_user, payload):
    user, _ = onboard(client, auth, make_user)
    assert client.post("/classify", json=payload, headers=auth(user)).status_code == 422


def test_a_company_id_in_the_body_is_ignored(client, auth, make_user):
    user_a, company_a = onboard(client, auth, make_user, "A Co")
    _, company_b = onboard(client, auth, make_user, "B Co")
    client.post("/classify", json={"text": "hello", "company_id": str(company_b)}, headers=auth(user_a))
    with engine.connect() as conn:
        assert conn.execute(text("select company_id from messages")).scalar_one() == company_a


def test_list_messages_newest_first_with_filters_and_paging(client, auth, make_user):
    user, _ = onboard(client, auth, make_user)
    headers = auth(user)
    for body in ["first hello", "second refund chahiyo", "third scam message", "fourth hello again"]:
        client.post("/classify", json={"text": body}, headers=headers)

    everything = client.get("/messages", headers=headers).json()
    assert [m["raw_text"] for m in everything] == ["fourth hello again", "third scam message", "second refund chahiyo", "first hello"]

    assert [m["raw_text"] for m in client.get("/messages?limit=2", headers=headers).json()] == ["fourth hello again", "third scam message"]
    older = client.get("/messages", params={"limit": 2, "before": everything[1]["created_at"]}, headers=headers).json()
    assert [m["raw_text"] for m in older] == ["second refund chahiyo", "first hello"]

    assert [m["raw_text"] for m in client.get("/messages?urgency=critical", headers=headers).json()] == ["third scam message"]
    assert [m["raw_text"] for m in client.get("/messages?category=refund_request", headers=headers).json()] == ["second refund chahiyo"]
    assert client.get("/messages?limit=0", headers=headers).status_code == 422
    assert client.get("/messages?limit=101", headers=headers).status_code == 422
    assert client.get("/messages?urgency=urgent", headers=headers).status_code == 422


# ---- one company must never see another's data ----------------------------------------

def test_companies_cannot_see_each_others_messages(client, auth, make_user):
    user_a, _ = onboard(client, auth, make_user, "Company A")
    user_b, _ = onboard(client, auth, make_user, "Company B")
    secret = client.post("/classify", json={"text": "A's private message"}, headers=auth(user_a)).json()
    client.post("/classify", json={"text": "B's message"}, headers=auth(user_b))

    assert [m["raw_text"] for m in client.get("/messages", headers=auth(user_a)).json()] == ["A's private message"]
    assert [m["raw_text"] for m in client.get("/messages", headers=auth(user_b)).json()] == ["B's message"]

    # B asking for A's message looks the same as asking for one that does not exist
    stolen = client.get(f"/messages/{secret['id']}", headers=auth(user_b))
    missing = client.get(f"/messages/{uuid.uuid4()}", headers=auth(user_b))
    assert stolen.status_code == missing.status_code == 404
    assert stolen.json() == missing.json()

    corrected = client.post("/messages/correct", json={"message_id": secret["id"], "corrected_urgency": "critical"}, headers=auth(user_b))
    assert corrected.status_code == 404
    with engine.connect() as conn:
        assert conn.execute(text("select count(*) from corrections")).scalar_one() == 0
        unchanged = conn.execute(text("select predicted_urgency from messages where id = :id"), {"id": secret["id"]}).scalar_one()
    assert unchanged == secret["predicted_urgency"] != "critical"


def test_choosing_another_companys_id_in_the_header_is_refused(client, auth, make_user):
    user_a, _ = onboard(client, auth, make_user, "Company A")
    _, company_b = onboard(client, auth, make_user, "Company B")
    response = client.get("/messages", headers=auth(user_a, company_id=company_b))
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "not_a_member"


def test_a_user_in_two_companies_must_say_which(client, auth, make_user):
    user = make_user()
    first = client.post("/companies", json={"name": "First Co"}, headers=auth(user)).json()["id"]
    second = client.post("/companies", json={"name": "Second Co"}, headers=auth(user)).json()["id"]

    ambiguous = client.post("/classify", json={"text": "hello"}, headers=auth(user))
    assert ambiguous.status_code == 400
    assert ambiguous.json()["detail"]["code"] == "company_required"

    client.post("/classify", json={"text": "in first"}, headers=auth(user, company_id=uuid.UUID(first)))
    client.post("/classify", json={"text": "in second"}, headers=auth(user, company_id=uuid.UUID(second)))
    assert [m["raw_text"] for m in client.get("/messages", headers=auth(user, company_id=uuid.UUID(first))).json()] == ["in first"]
    assert [m["raw_text"] for m in client.get("/messages", headers=auth(user, company_id=uuid.UUID(second))).json()] == ["in second"]


# ---- corrections ------------------------------------------------------------------------

def test_correction_updates_the_message_and_logs_the_original_guess(client, auth, make_user):
    user, _ = onboard(client, auth, make_user)
    headers = auth(user)
    message = client.post("/classify", json={"text": "maile order gareko 3 din vayo ajhai aayena"}, headers=headers).json()
    assert (message["predicted_category"], message["predicted_urgency"]) == ("delivery_delay", "medium")

    saved = client.post("/messages/correct", json={"message_id": message["id"], "corrected_category": "wheres_my_order"}, headers=headers)
    assert saved.status_code == 200 and saved.json()["status"] == "saved"

    live = client.get(f"/messages/{message['id']}", headers=headers).json()
    assert (live["predicted_category"], live["predicted_urgency"]) == ("wheres_my_order", "medium")
    assert live["raw_text"] == message["raw_text"]

    with engine.connect() as conn:
        row = conn.execute(text("select * from corrections")).one()
    assert row.original_category == "delivery_delay" and row.corrected_category == "wheres_my_order"
    assert row.original_urgency == "medium" and row.corrected_urgency is None  # urgency was not reviewed
    assert row.corrected_by == user


def test_a_second_correction_still_records_the_systems_first_guess(client, auth, make_user):
    user, _ = onboard(client, auth, make_user)
    headers = auth(user)
    message = client.post("/classify", json={"text": "maile order gareko 3 din vayo ajhai aayena"}, headers=headers).json()
    for category in ("wheres_my_order", "general_question"):
        assert client.post("/messages/correct", json={"message_id": message["id"], "corrected_category": category}, headers=headers).status_code == 200

    with engine.connect() as conn:
        rows = conn.execute(text("select original_category, corrected_category from corrections order by created_at")).all()
    assert [(r.original_category, r.corrected_category) for r in rows] == [
        ("delivery_delay", "wheres_my_order"),
        ("delivery_delay", "general_question"),  # not "wheres_my_order"
    ]


def test_correction_needs_at_least_one_field_and_a_real_label(client, auth, make_user):
    user, _ = onboard(client, auth, make_user)
    headers = auth(user)
    message = client.post("/classify", json={"text": "hello"}, headers=headers).json()
    assert client.post("/messages/correct", json={"message_id": message["id"]}, headers=headers).status_code == 422
    assert client.post("/messages/correct", json={"message_id": message["id"], "corrected_category": "nonsense"}, headers=headers).status_code == 422
    assert client.post("/messages/correct", json={"message_id": "not-a-uuid", "corrected_urgency": "low"}, headers=headers).status_code == 422


# ---- the rest -----------------------------------------------------------------------------

def test_the_original_text_cannot_be_edited_in_the_database(client, auth, make_user):
    user, _ = onboard(client, auth, make_user)
    client.post("/classify", json={"text": "exactly what the customer wrote"}, headers=auth(user))
    with pytest.raises(Exception, match="raw_text is never edited"):
        with engine.begin() as conn:
            conn.execute(text("update messages set raw_text = 'changed'"))


def test_cors_allows_the_frontend_origin_and_the_headers_it_needs(client):
    ok = client.options(
        "/classify",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type,x-company-id"},
    )
    assert ok.status_code == 200
    assert ok.headers["access-control-allow-origin"] == "http://localhost:5173"

    other = client.options("/classify", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in other.headers


def test_database_outage_gives_a_short_503(client, auth, make_user, monkeypatch):
    user, _ = onboard(client, auth, make_user)
    from sqlalchemy.exc import OperationalError

    def boom(*args, **kwargs):
        raise OperationalError("select 1", {}, Exception("connection refused"))

    monkeypatch.setattr("app.core.deps.select", boom)
    quiet = TestClient(app, raise_server_exceptions=False)
    response = quiet.get("/messages", headers=auth(user))
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "database_unavailable"
    assert "refused" not in response.text


def test_startup_stops_with_a_clear_message_when_supabase_url_is_missing(db_clean, monkeypatch):
    monkeypatch.setattr(settings, "supabase_url", "")
    with pytest.raises(RuntimeError, match="SUPABASE_URL"):
        with TestClient(app):
            pass
