"""The Live Inbox: reading conversations and everything an agent can do to one."""

import uuid

import pytest
from sqlalchemy import text

from app.core.database import engine

DELIVERY = "maile order gareko 3 din vayo ajhai aayena"
SCAM = "someone hacked my account and the money was taken"


def sql(query, **params):
    with engine.begin() as conn:
        result = conn.execute(text(query), params)
        return result.all() if result.returns_rows else []


# ---- what the pipeline stores --------------------------------------------------------------------------

def test_a_new_message_gets_a_ref_product_category_issue_team_and_timeline(ws):
    ws.send(DELIVERY)
    m = ws.inbox()["messages"][0]
    assert m["id"] == "MSG-1001"
    assert (m["category"], m["supportCategory"]) == ("Delivery", "delivery_delay")
    assert m["status"] == "New" and m["owner"] is None
    assert m["cluster"] == "late-window"
    assert m["team"] == "Operations"
    assert m["lang"] == "Roman Nepali"
    assert m["channel"] == "Marketplace API"
    assert m["reply"].startswith("Namaste there!")  # no customer name known yet
    assert [a["text"] for a in m["activity"]][0] == "Received via Marketplace API"
    assert m["activity"][1]["text"].startswith("Classified as Delivery")
    assert m["customer"]["name"] == "Customer" and m["order"]["hub"] is None


def test_refs_count_up_per_company(ws, auth, make_user):
    ws.send(DELIVERY)
    ws.send(DELIVERY)
    other = make_user("other@zeta.com")
    c = ws.client.post("/companies", json={"name": "Zeta"}, headers=auth(other, email="other@zeta.com")).json()
    h = auth(other, uuid.UUID(c["id"]), email="other@zeta.com")
    ws.client.post("/classify", json={"text": DELIVERY}, headers=h)
    assert [m["id"] for m in ws.inbox()["messages"]] == ["MSG-1002", "MSG-1001"]
    assert [m["id"] for m in ws.inbox(headers=h)["messages"]] == ["MSG-1001"]


def test_context_from_the_caller_shows_on_the_message(ws):
    ws.send(DELIVERY, channel="WhatsApp", context={
        "customer": {"name": "Sita Rai", "tier": "Gold member", "orders": 12, "phone": "+977 9801234567"},
        "order": {"id": "ORD-9", "hub": "A", "courier": "X", "amount": 2500, "evil": "dropped"},
        "product": {"sku": "SKU-1", "name": "Kettle"},
        "extra": {"campaign": "dashain", "nested": {"no": 1}},
    })
    m = ws.inbox()["messages"][0]
    assert m["channel"] == "WhatsApp"
    assert m["customer"]["name"] == "Sita Rai" and m["customer"]["orders"] == 12
    assert m["order"]["id"] == "ORD-9" and m["order"]["hub"] == "A" and "evil" not in m["order"]
    assert m["product"]["name"] == "Kettle"
    assert m["extra"] == {"campaign": "dashain"}  # only plain values are kept
    assert m["reply"].startswith("Namaste Sita!")


def test_safety_words_force_fraud_safety_and_critical(ws):
    ws.send(SCAM)
    m = ws.inbox()["messages"][0]
    assert (m["category"], m["urgency"], m["fraud"], m["safetyOverride"]) == ("Fraud-Safety", "Critical", "flagged", True)
    assert m["fraudReasons"]
    assert m["team"] == "Trust & Safety"


def test_a_company_keyword_raises_urgency_and_is_written_in_the_timeline(ws):
    kw = {"Critical": "scam", "High": "ajhai", "Medium": "", "Low": ""}
    assert ws.client.put("/settings/keywords", json={"value": kw}, headers=ws.h).status_code == 200
    ws.send(DELIVERY)
    m = ws.inbox()["messages"][0]
    assert m["urgency"] == "High"
    assert any("Urgency rule matched the word 'ajhai'" in a["text"] for a in m["activity"])


def test_the_low_list_never_lowers_a_high_message(ws):
    ws.client.put("/settings/keywords", json={"value": {"Critical": "", "High": "refund", "Medium": "", "Low": "thanks"}}, headers=ws.h)
    ws.send("thanks but refund garnus ma ko paisa katyo")
    assert ws.inbox()["messages"][0]["urgency"] in ("High", "Critical")


def test_the_company_can_map_a_support_label_to_another_product_category(ws):
    ws.send("password reset garna sakdina")
    assert ws.inbox()["messages"][0]["category"] == "Account"
    r = ws.client.put("/settings/categoryMap", json={"value": {"password_reset": "Technical-Platform"}}, headers=ws.h)
    assert r.status_code == 200
    ws.send("password reset garna sakdina")
    assert ws.inbox()["messages"][0]["category"] == "Technical-Platform"


def test_preview_decides_without_storing(ws):
    r = ws.client.post("/inbox/preview", json={"text": SCAM}, headers=ws.h).json()
    assert r["category"] == "Fraud-Safety" and r["urgency"] == "Critical" and r["safetyOverride"] is True
    assert ws.inbox()["messages"] == []


# ---- reading ------------------------------------------------------------------------------------------------

def test_updated_after_returns_only_what_changed(ws):
    ws.send(DELIVERY)
    ws.send(DELIVERY)
    first = ws.inbox()
    server_time = first["serverTime"]
    import time

    time.sleep(0.05)
    sql("alter table messages disable trigger messages_touch")
    sql("update messages set updated_at = clock_timestamp() - interval '1 hour'")  # make both old
    sql("alter table messages enable trigger messages_touch")
    ws.client.post("/inbox/messages/MSG-1002/resolve", headers=ws.h)
    changed = ws.inbox(updated_after=server_time)["messages"]
    assert [m["id"] for m in changed] == ["MSG-1002"]


def test_old_messages_are_left_out_unless_asked_for(ws):
    ws.send(DELIVERY)
    sql("update messages set created_at = now() - interval '30 days'")
    assert ws.inbox()["messages"] == []
    assert len(ws.inbox(days=60)["messages"]) == 1


def test_the_limit_is_reported_as_truncated(ws):
    for _ in range(3):
        ws.send(DELIVERY)
    body = ws.inbox(limit=2)
    assert len(body["messages"]) == 2 and body["truncated"] is True


def test_a_bad_ref_is_a_plain_404(ws):
    for ref in ("MSG-9999", "nonsense", "MSG-abc", "MSG-99999999999999999999999"):
        r = ws.client.get(f"/inbox/messages/{ref}", headers=ws.h)
        assert r.status_code == 404 and r.json()["detail"]["code"] == "message_not_found"


# ---- replying and resolving -----------------------------------------------------------------------------------

def test_reply_marks_pending_and_records_times(ws):
    ws.send(DELIVERY)
    r = ws.client.post("/inbox/messages/MSG-1001/reply", json={"text": "  We are on it.  "}, headers=ws.h)
    assert r.status_code == 200, r.text
    body = r.json()
    m = body["message"]
    assert body["delivery"] == {"status": "internal", "error": None}
    assert m["status"] == "Pending" and m["owner"] == "Olivia Owner" and m["handledBy"] == "Olivia Owner"
    assert m["replies"][0]["text"] == "We are on it." and m["replies"][0]["by"] == "Olivia Owner"
    assert m["firstReplyMins"] == 0 and m["resolveMins"] is None


def test_reply_and_resolve_in_one_step(ws):
    ws.send(DELIVERY)
    m = ws.client.post("/inbox/messages/MSG-1001/reply", json={"text": "Done.", "resolve": True}, headers=ws.h).json()["message"]
    assert m["status"] == "Resolved" and m["resolveMins"] == 0
    assert m["activity"][-1]["text"] == "Reply sent and resolved"


def test_an_empty_reply_is_refused(ws):
    ws.send(DELIVERY)
    for body in ({"text": ""}, {"text": "   "}, {}):
        assert ws.client.post("/inbox/messages/MSG-1001/reply", json=body, headers=ws.h).status_code == 422
    assert ws.by_ref("MSG-1001")["replies"] == []


def test_resolve_without_replying_keeps_first_reply_empty(ws):
    ws.send(DELIVERY)
    m = ws.client.post("/inbox/messages/MSG-1001/resolve", headers=ws.h).json()
    assert m["status"] == "Resolved" and m["firstReplyMins"] is None and m["resolveMins"] == 0 and m["handledBy"] == "Olivia Owner"


def test_opening_takes_the_conversation_once(ws):
    ws.send(DELIVERY)
    m = ws.client.post("/inbox/messages/MSG-1001/open", headers=ws.h).json()
    assert m["status"] == "Open" and m["owner"] == "Olivia Owner"
    again = ws.client.post("/inbox/messages/MSG-1001/open", headers=ws.h).json()
    assert [a["text"] for a in again["activity"]].count("Opened by Olivia Owner") == 1


def test_notes(ws):
    ws.send(DELIVERY)
    m = ws.client.post("/inbox/messages/MSG-1001/notes", json={"text": "Called the rider"}, headers=ws.h).json()
    assert m["notes"][0]["text"] == "Called the rider" and m["notes"][0]["by"] == "Olivia Owner"


def test_bulk_reply_addresses_each_customer_by_first_name(ws):
    ws.send(DELIVERY, context={"customer": {"name": "Sita Rai"}})
    ws.send(DELIVERY, context={"customer": {"name": "Ram Thapa"}})
    r = ws.client.post("/inbox/messages/bulk-reply", json={"ids": ["MSG-1001", "MSG-1002", "MSG-4040"], "issue_id": "late-window", "resolve": True}, headers=ws.h).json()
    assert [(x["id"], x["ok"]) for x in r["results"]] == [("MSG-1001", True), ("MSG-1002", True), ("MSG-4040", False)]
    texts = {m["id"]: m["replies"][0]["text"] for m in r["messages"]}
    assert texts["MSG-1001"].startswith("Namaste Sita!") and texts["MSG-1002"].startswith("Namaste Ram!")
    assert all(m["status"] == "Resolved" and m["replies"][0]["kind"] == "group_reply" for m in r["messages"])
    audit = ws.client.get("/audit", headers=ws.h).json()["entries"]
    assert any(e["action"] == "Group reply sent" and e["detail"].startswith("2 conversations") for e in audit)


def test_bulk_reply_to_an_unknown_issue(ws):
    ws.send(DELIVERY)
    assert ws.client.post("/inbox/messages/bulk-reply", json={"ids": ["MSG-1001"], "issue_id": "nope"}, headers=ws.h).status_code == 404


# ---- ownership ---------------------------------------------------------------------------------------------------

def test_a_manager_assigns_and_unassigns(ws):
    agent, _ = ws.member("agent", "ram@acme.com")
    ws.send(DELIVERY)
    m = ws.client.post("/inbox/messages/MSG-1001/assign", json={"owner_id": str(agent)}, headers=ws.h).json()
    assert m["owner"] == "Ram" and m["ownerId"] == str(agent) and m["status"] == "Open"
    m = ws.client.post("/inbox/messages/MSG-1001/assign", json={"owner_id": None}, headers=ws.h).json()
    assert m["owner"] is None


def test_an_agent_may_only_take_a_conversation_for_themself(ws):
    me, h = ws.member("agent", "ram@acme.com")
    other, _ = ws.member("agent", "sita@acme.com")
    ws.send(DELIVERY)
    assert ws.client.post("/inbox/messages/MSG-1001/assign", json={"owner_id": str(other)}, headers=h).status_code == 403
    assert ws.client.post("/inbox/messages/MSG-1001/assign", json={"owner_id": str(me)}, headers=h).json()["owner"] == "Ram"


def test_assigning_to_someone_outside_the_company_is_refused(ws, make_user):
    stranger = make_user("stranger@x.com")
    ws.send(DELIVERY)
    r = ws.client.post("/inbox/messages/MSG-1001/assign", json={"owner_id": str(stranger)}, headers=ws.h)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "unknown_member"


def test_escalating_hands_it_to_a_team(ws):
    ws.send(DELIVERY)
    m = ws.client.post("/inbox/messages/MSG-1001/escalate", json={"team": "Payments"}, headers=ws.h).json()
    assert (m["team"], m["escalated"], m["owner"], m["status"]) == ("Payments", True, "Payments team", "Open")


def test_auto_assign_least_open(ws):
    a, _ = ws.member("agent", "ram@acme.com")
    b, _ = ws.member("agent", "sita@acme.com")
    sla = ws.client.get("/settings", headers=ws.h).json()["sla"]
    sla["assignMode"] = "least-open"
    assert ws.client.put("/settings/sla", json={"value": sla}, headers=ws.h).status_code == 200
    for _ in range(4):
        ws.send(DELIVERY)
    owners = [m["owner"] for m in ws.inbox()["messages"]]
    assert sorted(owners) == ["Ram", "Ram", "Sita", "Sita"]
    assert all(m["status"] == "Open" for m in ws.inbox()["messages"])
    assert "Assigned to" in ws.inbox()["messages"][0]["activity"][-1]["text"]


def test_auto_assign_round_robin_and_manual(ws):
    ws.member("agent", "ram@acme.com")
    ws.member("manager", "sita@acme.com")
    sla = ws.client.get("/settings", headers=ws.h).json()["sla"]
    sla["assignMode"] = "round-robin"
    ws.client.put("/settings/sla", json={"value": sla}, headers=ws.h)
    for _ in range(4):
        ws.send(DELIVERY)
    owners = [m["owner"] for m in reversed(ws.inbox()["messages"])]
    assert owners[0] != owners[1] and owners[0] == owners[2] and owners[1] == owners[3]
    sla["assignMode"] = "manual"
    ws.client.put("/settings/sla", json={"value": sla}, headers=ws.h)
    ws.send(DELIVERY)
    assert ws.inbox()["messages"][0]["owner"] is None


def test_viewers_are_never_assigned_work(ws):
    ws.member("viewer", "view@acme.com")
    ws.send(DELIVERY)
    assert ws.inbox()["messages"][0]["owner"] != "View"


# ---- labels ------------------------------------------------------------------------------------------------------------

def test_correcting_the_category_keeps_the_first_system_answer(ws):
    ws.send(DELIVERY)
    m = ws.client.post("/inbox/messages/MSG-1001/correct", json={"category": "Order"}, headers=ws.h).json()
    assert (m["category"], m["originalCategory"], m["corrected"], m["labelConfirmed"]) == ("Order", "Delivery", True, False)
    assert m["supportCategory"] == "wheres_my_order"  # Order <-> wheres_my_order correspond one to one
    assert m["cluster"] == "wrong-item" and m["team"] == "Operations"
    # a second correction still remembers the FIRST answer
    m = ws.client.post("/inbox/messages/MSG-1001/correct", json={"category": "Payment"}, headers=ws.h).json()
    assert (m["category"], m["originalCategory"]) == ("Payment", "Delivery")
    rows = sql("select original_ui_category, corrected_ui_category, original_category, corrected_category from corrections order by created_at")
    assert [tuple(r) for r in rows] == [("Delivery", "Order", "delivery_delay", "wheres_my_order"), ("Delivery", "Payment", "delivery_delay", "payment_failure")]


def test_a_category_without_a_support_label_leaves_the_support_label_alone(ws):
    ws.send(DELIVERY)
    m = ws.client.post("/inbox/messages/MSG-1001/correct", json={"category": "Return"}, headers=ws.h).json()
    assert m["category"] == "Return" and m["supportCategory"] == "delivery_delay"
    assert sql("select corrected_category from corrections")[0][0] is None


def test_a_correction_to_the_support_label_endpoint_moves_the_product_category(ws):
    ws.send(DELIVERY)
    uuid_ = ws.inbox()["messages"][0]["uuid"]
    r = ws.client.post("/messages/correct", json={"message_id": uuid_, "corrected_category": "refund_request"}, headers=ws.h)
    assert r.status_code == 200
    m = ws.by_ref("MSG-1001")
    assert (m["category"], m["supportCategory"], m["originalCategory"], m["corrected"]) == ("Refund", "refund_request", "Delivery", True)


def test_correcting_urgency_remembers_the_original(ws):
    ws.send(DELIVERY)
    before = ws.by_ref("MSG-1001")["urgency"]
    m = ws.client.post("/inbox/messages/MSG-1001/correct", json={"urgency": "Critical"}, headers=ws.h).json()
    assert m["urgency"] == "Critical" and m["urgencyOriginal"] == before and m["corrected"] is False
    assert sql("select original_urgency, corrected_urgency from corrections")[0][1] == "critical"


def test_moving_to_a_category_uses_that_categorys_default_urgency(ws):
    ws.send(DELIVERY)
    tax = ws.client.get("/settings", headers=ws.h).json()["taxonomy"]
    for t in tax:
        if t["name"] == "Payment":
            t["urgency"] = "High"
    ws.client.put("/settings/taxonomy", json={"value": tax}, headers=ws.h)
    m = ws.client.post("/inbox/messages/MSG-1001/correct", json={"category": "Payment"}, headers=ws.h).json()
    assert m["urgency"] == "High" and m["team"] == "Payments"


def test_fraud_safety_urgency_cannot_be_lowered(ws):
    ws.send(SCAM)
    r = ws.client.post("/inbox/messages/MSG-1001/correct", json={"urgency": "Low"}, headers=ws.h)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "locked_category"
    assert ws.by_ref("MSG-1001")["urgency"] == "Critical"


def test_correct_needs_something_to_change_and_a_real_category(ws):
    ws.send(DELIVERY)
    assert ws.client.post("/inbox/messages/MSG-1001/correct", json={}, headers=ws.h).status_code == 422
    assert ws.client.post("/inbox/messages/MSG-1001/correct", json={"category": "Nope"}, headers=ws.h).status_code == 422
    assert ws.client.post("/inbox/messages/MSG-1001/correct", json={"urgency": "Urgent"}, headers=ws.h).status_code == 422


def test_confirm_label(ws):
    ws.send(DELIVERY)
    assert ws.client.post("/inbox/messages/MSG-1001/confirm-label", headers=ws.h).json()["labelConfirmed"] is True


def test_fraud_review(ws):
    ws.send(SCAM)
    assert ws.client.post("/inbox/messages/MSG-1001/fraud", json={"state": "safe"}, headers=ws.h).json()["fraud"] == "safe"
    assert ws.client.post("/inbox/messages/MSG-1001/fraud", json={"state": "confirmed"}, headers=ws.h).json()["fraud"] == "confirmed"
    assert ws.client.post("/inbox/messages/MSG-1001/fraud", json={"state": "maybe"}, headers=ws.h).status_code == 422
    ws.send(DELIVERY)
    r = ws.client.post("/inbox/messages/MSG-1002/fraud", json={"state": "safe"}, headers=ws.h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "not_flagged"


def test_fraud_risk_picker(ws):
    ws.send(DELIVERY)
    m = ws.client.post("/inbox/messages/MSG-1001/fraud-risk", json={"risk": "Flagged"}, headers=ws.h).json()
    assert m["fraud"] == "flagged" and m["fraudReasons"] == ["Set by an agent"]
    assert ws.client.post("/inbox/messages/MSG-1001/fraud-risk", json={"risk": "Low"}, headers=ws.h).json()["fraud"] is None


def test_team_picker(ws):
    ws.send(DELIVERY)
    assert ws.client.post("/inbox/messages/MSG-1001/team", json={"team": "Customer Care"}, headers=ws.h).json()["team"] == "Customer Care"


# ---- undo --------------------------------------------------------------------------------------------------------------------

def test_undo_of_a_resolve(ws):
    ws.send(DELIVERY)
    ws.client.post("/inbox/messages/MSG-1001/resolve", headers=ws.h)
    m = ws.client.post("/inbox/messages/MSG-1001/restore", json={"status": "New"}, headers=ws.h).json()
    assert m["status"] == "New" and m["resolveMins"] is None and m["handledBy"] is None
    assert m["activity"][-1]["text"] == "Undid last action"


def test_undo_of_a_correction_removes_it_from_retraining(ws):
    ws.send(DELIVERY)
    ws.client.post("/inbox/messages/MSG-1001/correct", json={"category": "Order"}, headers=ws.h)
    m = ws.client.post("/inbox/messages/MSG-1001/restore", json={"category": "Delivery", "urgency": "Medium", "corrected": False}, headers=ws.h).json()
    assert (m["category"], m["corrected"], m["originalCategory"]) == ("Delivery", False, None)
    assert sql("select count(*) from corrections")[0][0] == 0


def test_an_agent_cannot_use_undo_to_hand_work_to_someone_else(ws):
    me, h = ws.member("agent", "ram@acme.com")
    other, _ = ws.member("agent", "sita@acme.com")
    ws.send(DELIVERY)
    r = ws.client.post("/inbox/messages/MSG-1001/restore", json={"owner_id": str(other)}, headers=h)
    assert r.status_code == 403
    assert ws.client.post("/inbox/messages/MSG-1001/restore", json={"owner_id": None}, headers=h).status_code == 200


def test_restore_rejects_nonsense(ws):
    ws.send(DELIVERY)
    assert ws.client.post("/inbox/messages/MSG-1001/restore", json={"status": "gone"}, headers=ws.h).status_code == 422
    assert ws.client.post("/inbox/messages/MSG-1001/restore", json={"fraud": "maybe"}, headers=ws.h).status_code == 422


# ---- who is allowed ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(
    "path,body",
    [
        ("/inbox/messages/MSG-1001/reply", {"text": "hi"}),
        ("/inbox/messages/MSG-1001/resolve", None),
        ("/inbox/messages/MSG-1001/open", None),
        ("/inbox/messages/MSG-1001/escalate", {"team": "Payments"}),
        ("/inbox/messages/MSG-1001/correct", {"category": "Order"}),
        ("/inbox/messages/MSG-1001/confirm-label", None),
        ("/inbox/messages/MSG-1001/notes", {"text": "x"}),
        ("/inbox/messages/MSG-1001/restore", {"status": "New"}),
        ("/inbox/messages/bulk-reply", {"ids": ["MSG-1001"], "issue_id": "late-window"}),
        ("/classify", {"text": "hello"}),
    ],
)
def test_a_viewer_can_read_but_not_change_anything(ws, path, body):
    _, viewer = ws.member("viewer", "view@acme.com")
    ws.send(DELIVERY)
    assert ws.client.get("/inbox/messages", headers=viewer).status_code == 200
    r = ws.client.post(path, json=body, headers=viewer) if body is not None else ws.client.post(path, headers=viewer)
    assert r.status_code == 403 and r.json()["detail"]["code"] == "forbidden"
    assert ws.by_ref("MSG-1001")["status"] == "New"


def test_another_company_gets_the_same_404_for_every_action(ws, auth, make_user):
    ws.send(DELIVERY)
    intruder = make_user("eve@evil.com")
    c = ws.client.post("/companies", json={"name": "Evil Corp"}, headers=auth(intruder, email="eve@evil.com")).json()
    h = auth(intruder, uuid.UUID(c["id"]), email="eve@evil.com")
    for method, path, body in [
        ("get", "/inbox/messages/MSG-1001", None),
        ("post", "/inbox/messages/MSG-1001/reply", {"text": "hi"}),
        ("post", "/inbox/messages/MSG-1001/resolve", None),
        ("post", "/inbox/messages/MSG-1001/correct", {"category": "Order"}),
        ("post", "/inbox/messages/MSG-1001/notes", {"text": "x"}),
    ]:
        r = getattr(ws.client, method)(path, headers=h, **({"json": body} if body else {}))
        assert r.status_code == 404 and r.json()["detail"]["code"] == "message_not_found", path
    assert ws.inbox(headers=h)["messages"] == []
    assert ws.by_ref("MSG-1001")["status"] == "New"


# ---- audit and the database -----------------------------------------------------------------------------------------------------------

def test_actions_leave_audit_entries_with_the_actors_name(ws):
    ws.send(DELIVERY)
    ws.client.post("/inbox/messages/MSG-1001/reply", json={"text": "hi", "resolve": True}, headers=ws.h)
    ws.client.post("/inbox/messages/MSG-1001/correct", json={"category": "Order"}, headers=ws.h)
    entries = ws.client.get("/audit", params={"type": "message"}, headers=ws.h).json()["entries"]
    assert [(e["actor"], e["action"], e["detail"]) for e in entries][:2] == [
        ("Olivia Owner", "Corrected classification", "MSG-1001"),
        ("Olivia Owner", "Reply sent and resolved", "MSG-1001"),
    ]


def test_the_database_refuses_to_edit_the_customers_words_or_the_number(ws):
    ws.send(DELIVERY)
    for statement in ("update messages set raw_text = 'changed'", "update messages set number = 5"):
        with pytest.raises(Exception, match="cannot change|never edited"):
            sql(statement)


def test_deleting_a_message_removes_its_replies_notes_and_activity(ws):
    ws.send(DELIVERY)
    ws.client.post("/inbox/messages/MSG-1001/reply", json={"text": "hi"}, headers=ws.h)
    ws.client.post("/inbox/messages/MSG-1001/notes", json={"text": "n"}, headers=ws.h)
    sql("delete from messages")
    assert [sql(f"select count(*) from {t}")[0][0] for t in ("message_replies", "message_notes", "message_activity")] == [0, 0, 0]
