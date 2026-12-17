"""Workspace start-up, Settings, issues, ops numbers, team, alerts and the audit trail."""

import copy
import uuid

import pytest
from sqlalchemy import text

from app.core.database import engine

DELIVERY = "maile order gareko 3 din vayo ajhai aayena"


def sql(query, **params):
    with engine.begin() as conn:
        result = conn.execute(text(query), params)
        return result.all() if result.returns_rows else []


def error_code(response):
    return response.json()["detail"]["code"]


def put(ws, path, value, headers=None, **extra):
    return ws.client.put(path, json={"value": value, **extra}, headers=headers or ws.h)


def audit_lines(ws, **params):
    r = ws.client.get("/audit", params=params, headers=ws.h)
    assert r.status_code == 200, r.text
    return r.json()


# ---- start-up ---------------------------------------------------------------------------------------

def test_the_workspace_call_gives_the_screens_everything_to_start(ws):
    r = ws.client.get("/workspace", headers=ws.h)
    assert r.status_code == 200, r.text
    w = r.json()
    assert w["company"]["name"] == "Acme Mart"
    assert w["me"]["name"] == "Olivia Owner" and w["me"]["role"] == "Admin" and w["me"]["roleKey"] == "owner"
    assert len(w["clusters"]) == 13 and w["clusters"][-1]["id"] == "other"
    assert len(w["settings"]["taxonomy"]) == 13
    assert set(w["settings"]) >= {"workspace", "taxonomy", "keywords", "minConfidence", "sla", "privacy", "categoryMap", "team", "sources", "enterprise"}
    assert w["settings"]["team"][0]["name"] == "Olivia Owner"
    assert set(w["alerts"]) == {"rules", "states", "signals", "investigations", "outcomes"}
    assert set(w["alerts"]["rules"]) == {"critical-waiting", "fraud-flags", "sla-overdue", "unassigned", "source", "low-confidence"}
    assert w["ops"]["products"] == [] and w["ops"]["sellers"] == []  # a new company has no invented numbers
    assert w["serverTime"]


def test_a_company_created_before_the_workspace_migration_is_filled_in_on_first_read(ws):
    sql("delete from issue_clusters where company_id = :c", c=ws.company_id)
    sql("delete from ops_snapshots where company_id = :c", c=ws.company_id)
    sql("delete from company_settings where company_id = :c", c=ws.company_id)
    w = ws.client.get("/workspace", headers=ws.h).json()
    assert len(w["clusters"]) == 13 and w["settings"]["workspace"]["name"] == "Acme Mart"
    assert sql("select count(*) from company_settings where company_id = :c", c=ws.company_id)[0][0] == 1


def test_a_viewer_sees_the_workspace_but_not_the_enterprise_connections(ws):
    _, viewer = ws.member("viewer", "v@acme.com")
    w = ws.client.get("/workspace", headers=viewer).json()
    assert w["me"]["role"] == "Viewer"
    assert w["settings"]["enterprise"] == {"connections": []}


def test_changing_your_own_name(ws):
    r = ws.client.patch("/me/profile", json={"name": "  Olivia   O. "}, headers=ws.h)
    assert r.json() == {"name": "Olivia O."}
    assert ws.client.get("/workspace", headers=ws.h).json()["me"]["name"] == "Olivia O."


def test_two_people_cannot_share_a_name(ws):
    uid, headers = ws.member("agent", "dup@acme.com")
    sql("update company_members set display_name = 'Sam' where user_id = :u", u=uid)
    r = ws.client.patch("/me/profile", json={"name": "sam"}, headers=ws.h)
    assert r.status_code == 409 and error_code(r) == "name_taken"


# ---- settings -----------------------------------------------------------------------------------------

def settings(ws):
    return ws.client.get("/settings", headers=ws.h).json()


def test_renaming_the_workspace_renames_the_company(ws):
    value = copy.deepcopy(settings(ws)["workspace"])
    value["name"] = "Acme Mart Nepal"
    r = put(ws, "/settings/workspace", value, summary="renamed")
    assert r.status_code == 200, r.text
    assert ws.client.get("/me", headers=ws.h).json()["companies"][0]["name"] == "Acme Mart Nepal"
    entries = audit_lines(ws, type="settings")["entries"]
    assert entries[0]["action"] == "Updated workspace" and entries[0]["actor"] == "Olivia Owner" and entries[0]["detail"] == "renamed"


@pytest.mark.parametrize("change", [
    {"timezone": "Mars/Olympus"},
    {"hoursStart": "18:00", "hoursEnd": "09:00"},
    {"hoursStart": "9am"},
    {"workDays": []},
    {"workDays": ["Mon", "Mon"]},
    {"size": "huge"},
    {"name": "   "},
    {"surprise": 1},
])
def test_workspace_settings_that_make_no_sense_are_refused(ws, change):
    value = {**settings(ws)["workspace"], **change}
    r = put(ws, "/settings/workspace", value)
    assert r.status_code == 422 and error_code(r) == "invalid_value"


def test_only_admins_change_settings(ws):
    _, manager = ws.member("manager", "m@acme.com")
    _, agent = ws.member("agent", "a@acme.com")
    for h in (manager, agent):
        assert put(ws, "/settings/minConfidence", 70, headers=h).status_code == 403
    assert put(ws, "/settings/minConfidence", 70).status_code == 200


def test_an_unknown_section_is_a_404(ws):
    assert put(ws, "/settings/nonsense", 1).status_code == 404


def test_taxonomy_changes_urgency_and_team_but_fraud_stays_critical_and_locked(ws):
    tax = settings(ws)["taxonomy"]
    for t in tax:
        if t["name"] == "Delivery":
            t["urgency"], t["team"] = "High", "Logistics"
    r = put(ws, "/settings/taxonomy", tax)
    assert r.status_code == 200, r.text
    after = {t["name"]: t for t in settings(ws)["taxonomy"]}
    assert after["Delivery"]["urgency"] == "High" and after["Delivery"]["team"] == "Logistics"
    assert after["Fraud-Safety"]["urgency"] == "Critical" and after["Fraud-Safety"]["locked"] is True
    ws.send(DELIVERY)
    m = ws.inbox()["messages"][0]
    assert m["team"] == "Logistics"  # new conversations go to the team set here
    assert m["urgency"] == "Medium"  # the urgency set here is the default for corrections, not a floor on what the model says
    ws.client.post(f"/inbox/messages/{m['id']}/correct", json={"category": "Payment"}, headers=ws.h)
    ws.client.post(f"/inbox/messages/{m['id']}/correct", json={"category": "Delivery"}, headers=ws.h)
    assert ws.by_ref(m["id"])["urgency"] == "High"


def test_taxonomy_cannot_lower_fraud_or_drop_a_category(ws):
    tax = settings(ws)["taxonomy"]
    lowered = [{**t, "urgency": "Low"} if t["name"] == "Fraud-Safety" else t for t in tax]
    assert put(ws, "/settings/taxonomy", lowered).status_code == 422
    assert put(ws, "/settings/taxonomy", tax[1:]).status_code == 422
    assert put(ws, "/settings/taxonomy", tax + [tax[0]]).status_code == 422
    assert put(ws, "/settings/taxonomy", "nope").status_code == 422


def test_keywords_and_review_threshold(ws):
    kw = {"Critical": "refund nai aayena", "High": "", "Medium": "", "Low": "thank you"}
    assert put(ws, "/settings/keywords", kw).status_code == 200
    assert settings(ws)["keywords"]["Critical"] == "refund nai aayena"
    assert put(ws, "/settings/keywords", {"Urgent": "x"}).status_code == 422
    assert put(ws, "/settings/minConfidence", 80).status_code == 200
    assert settings(ws)["minConfidence"] == 80
    for bad in (49, 96, True, "70", 70.5):
        assert put(ws, "/settings/minConfidence", bad).status_code == 422


def test_routing_and_sla(ws):
    sla = copy.deepcopy(settings(ws)["sla"])
    sla["assignMode"], sla["firstResponse"]["High"], sla["escalateAfter"] = "least-open", 45, 90
    assert put(ws, "/settings/sla", sla).status_code == 200
    assert settings(ws)["sla"]["firstResponse"]["High"] == 45
    assert put(ws, "/settings/sla", {**sla, "assignMode": "random"}).status_code == 422
    assert put(ws, "/settings/sla", {**sla, "firstResponse": {"High": 5}}).status_code == 422
    assert put(ws, "/settings/sla", {**sla, "firstResponse": {**sla["firstResponse"], "Low": 0}}).status_code == 422


def test_privacy_retention_is_kept_in_step_with_the_company(ws):
    p = {**settings(ws)["privacy"], "retentionDays": "90", "maskPhone": True}
    assert put(ws, "/settings/privacy", p).status_code == 200
    assert sql("select data_retention_days from companies where id = :c", c=ws.company_id)[0][0] == 90
    assert put(ws, "/settings/privacy", {**p, "retentionDays": "30"}).status_code == 422


def test_phone_numbers_can_be_masked_for_everyone_who_reads_them(ws):
    ws.send(DELIVERY, context={"customer": {"name": "Sita", "phone": "+977 9801234567"}})
    assert ws.inbox()["messages"][0]["customer"]["phone"].endswith("4567")
    p = {**settings(ws)["privacy"], "maskPhone": True}
    put(ws, "/settings/privacy", p)
    phone = ws.inbox()["messages"][0]["customer"]["phone"]
    assert "9801" not in phone and phone.startswith("+977") and phone.endswith("67")


def test_category_mapping(ws):
    assert put(ws, "/settings/categoryMap", {"delivery_delay": "Delivery"}).status_code == 200
    assert settings(ws)["categoryMap"] == {"delivery_delay": "Delivery"}
    assert put(ws, "/settings/categoryMap", {"delivery_delay": "Spaceships"}).status_code == 422
    assert put(ws, "/settings/categoryMap", {"nope": "Delivery"}).status_code == 422
    assert put(ws, "/settings/categoryMap", ["x"]).status_code == 422


# ---- alert rules ---------------------------------------------------------------------------------------

def test_a_manager_can_change_alert_rules(ws):
    _, manager = ws.member("manager", "m@acme.com")
    rules = ws.client.get("/workspace", headers=ws.h).json()["alerts"]["rules"]
    rules["unassigned"]["minutes"] = 20
    r = ws.client.put("/alerts/rules", json={"value": rules}, headers=manager)
    assert r.status_code == 200, r.text
    assert ws.client.get("/workspace", headers=ws.h).json()["alerts"]["rules"]["unassigned"]["minutes"] == 20


def test_alert_rules_must_be_complete_and_sensible(ws):
    rules = ws.client.get("/workspace", headers=ws.h).json()["alerts"]["rules"]
    partial = {k: v for k, v in rules.items() if k != "source"}
    assert ws.client.put("/alerts/rules", json={"value": partial}, headers=ws.h).status_code == 422
    no_minutes = copy.deepcopy(rules)
    no_minutes["unassigned"].pop("minutes", None)
    assert ws.client.put("/alerts/rules", json={"value": no_minutes}, headers=ws.h).status_code == 422
    negative = copy.deepcopy(rules)
    negative["fraud-flags"]["threshold"] = -1
    assert ws.client.put("/alerts/rules", json={"value": negative}, headers=ws.h).status_code == 422


def test_an_agent_cannot_change_alert_rules(ws):
    _, agent = ws.member("agent", "a@acme.com")
    rules = ws.client.get("/workspace", headers=ws.h).json()["alerts"]["rules"]
    assert ws.client.put("/alerts/rules", json={"value": rules}, headers=agent).status_code == 403


# ---- issues ---------------------------------------------------------------------------------------------

def test_issues_can_be_edited_and_other_must_stay(ws):
    issues = ws.client.get("/clusters", headers=ws.h).json()
    assert len(issues) == 13
    kept = [i for i in issues if i["id"] != "late-window"]
    send = [{"id": i["id"], "name": i["name"], "ui_category": i["cat"], "unit": i["unit"], "headline": i["headline"], "hypothesis": i["hyp"], "reply_template": i["reply"], "keywords": i["keys"]} for i in kept]
    assert ws.client.put("/clusters", json={"value": [s for s in send if s["id"] != "other"]}, headers=ws.h).status_code == 422
    assert ws.client.put("/clusters", json={"value": send + [send[0]]}, headers=ws.h).status_code == 422
    assert ws.client.put("/clusters", json={"value": "x"}, headers=ws.h).status_code == 422


def test_deleting_an_issue_moves_its_conversations_to_other(ws):
    ws.send(DELIVERY)
    assert ws.inbox()["messages"][0]["cluster"] == "late-window"
    issues = ws.client.get("/clusters", headers=ws.h).json()
    send = [{"id": i["id"], "name": i["name"], "ui_category": i["cat"], "unit": i["unit"], "headline": i["headline"], "hypothesis": i["hyp"], "reply_template": i["reply"], "keywords": i["keys"]} for i in issues if i["id"] != "late-window"]
    r = ws.client.put("/clusters", json={"value": send}, headers=ws.h)
    assert r.status_code == 200 and len(r.json()) == 12
    assert ws.inbox()["messages"][0]["cluster"] == "other"
    assert audit_lines(ws, type="settings")["entries"][0]["action"] == "Updated issues"


def test_a_new_issue_catches_matching_messages(ws):
    issues = ws.client.get("/clusters", headers=ws.h).json()
    send = [{"id": i["id"], "name": i["name"], "ui_category": i["cat"], "unit": i["unit"], "headline": i["headline"], "hypothesis": i["hyp"], "reply_template": i["reply"], "keywords": i["keys"]} for i in issues]
    send.insert(0, {"id": "rider-rude", "name": "Rider was rude", "ui_category": "Delivery", "keywords": ["rider", "bad behaviour"]})
    assert ws.client.put("/clusters", json={"value": send}, headers=ws.h).status_code == 200
    ws.send("rider bad behaviour, maile order gareko 3 din vayo ajhai aayena")
    assert ws.inbox()["messages"][0]["cluster"] == "rider-rude"


def test_issue_ids_are_checked(ws):
    r = ws.client.put("/clusters", json={"value": [{"id": "Bad Id", "name": "x", "ui_category": "Delivery"}, {"id": "other", "name": "Other", "ui_category": "Other"}]}, headers=ws.h)
    assert r.status_code == 422


def test_only_admins_edit_issues(ws):
    _, manager = ws.member("manager", "m@acme.com")
    assert ws.client.put("/clusters", json={"value": []}, headers=manager).status_code == 403
    assert ws.client.get("/clusters", headers=manager).status_code == 200


# ---- ops numbers -----------------------------------------------------------------------------------------

OPS = {
    "hubs": {"A": {"city": "Kathmandu", "pos": [27.7, 85.3]}},
    "hubCourier": [["A", "Pathao", 120]],
    "providers": [["eSewa", 300]],
    "products": [{"sku": "SKU-1", "name": "Kettle", "seller": "Himal Home", "units": 40, "price": 2500}],
    "sellers": [{"name": "Himal Home", "orders": 900, "sla": 94.5, "target": 95}],
    "totals": {"orders": 4000, "events": 3000, "units": 6000, "sessions": 20000},
    "metrics": {"avgDeliveryDays": 3.2, "deliveryTarget": 3, "onTimeRate": 88, "paymentFailureRate": 2, "avgRefundDays": 6, "refundTarget": 5, "chargebackRate": 0.4, "returnRefundDays": {"Return": 7}},
    "volumeFloor": 2000,
}


def test_ops_numbers_replace_the_previous_ones(ws):
    _, manager = ws.member("manager", "m@acme.com")
    r = ws.client.put("/ops", json=OPS, headers=manager)
    assert r.status_code == 200, r.text
    got = ws.client.get("/ops", headers=ws.h).json()
    assert got["products"][0]["sku"] == "SKU-1" and got["totals"]["orders"] == 4000
    assert ws.client.get("/workspace", headers=ws.h).json()["ops"]["sellers"][0]["name"] == "Himal Home"
    assert ws.client.put("/ops", json={"products": []}, headers=ws.h).json()["products"] == []


@pytest.mark.parametrize("patch", [
    {"products": [{"sku": "", "name": "x", "seller": "y", "units": 1, "price": 1}]},
    {"products": [{"sku": "S", "name": "x", "seller": "y", "units": -1, "price": 1}]},
    {"metrics": {"onTimeRate": 140}},
    {"totals": {"orders": -5, "events": 0, "units": 0, "sessions": 0}},
    {"surprise": True},
])
def test_ops_numbers_that_make_no_sense_are_refused(ws, patch):
    r = ws.client.put("/ops", json=patch, headers=ws.h)
    assert r.status_code == 422 and error_code(r) == "invalid_value"


def test_an_agent_cannot_replace_ops_numbers(ws):
    _, agent = ws.member("agent", "a@acme.com")
    assert ws.client.put("/ops", json=OPS, headers=agent).status_code == 403
    assert ws.client.get("/ops", headers=agent).status_code == 200


# ---- deleting workspace data ---------------------------------------------------------------------------------

def test_deleting_data_needs_the_word_and_an_admin(ws):
    ws.send(DELIVERY)
    _, manager = ws.member("manager", "m@acme.com")
    assert ws.client.request("DELETE", "/workspace/data", json={"confirm": "DELETE"}, headers=manager).status_code == 403
    r = ws.client.request("DELETE", "/workspace/data", json={"confirm": "yes"}, headers=ws.h)
    assert r.status_code == 422 and error_code(r) == "not_confirmed"
    assert len(ws.inbox()["messages"]) == 1


def test_deleting_data_keeps_settings_team_and_the_audit_trail(ws):
    ws.send(DELIVERY)
    ws.send(DELIVERY)
    ws.client.put("/alerts/states/critical-waiting", json={"status": "acknowledged", "count": 2}, headers=ws.h)
    ws.client.post("/investigations", json={"cluster_id": "late-window"}, headers=ws.h)
    put(ws, "/settings/minConfidence", 66)
    r = ws.client.request("DELETE", "/workspace/data", json={"confirm": "DELETE"}, headers=ws.h)
    assert r.json() == {"deleted": 2}
    assert ws.inbox()["messages"] == []
    assert sql("select count(*) from message_activity where company_id = :c", c=ws.company_id)[0][0] == 0
    w = ws.client.get("/workspace", headers=ws.h).json()
    assert w["alerts"]["states"] == {} and w["alerts"]["investigations"] == []
    assert w["settings"]["minConfidence"] == 66 and len(w["settings"]["team"]) == 1
    assert audit_lines(ws, type="security")["entries"][0]["detail"] == "2 conversations"


def test_message_numbers_keep_counting_after_a_wipe(ws):
    ws.send(DELIVERY)
    ws.client.request("DELETE", "/workspace/data", json={"confirm": "DELETE"}, headers=ws.h)
    ws.send(DELIVERY)
    assert ws.inbox()["messages"][0]["id"] == "MSG-1002"


# ---- team ---------------------------------------------------------------------------------------------------

def test_inviting_a_teammate(ws):
    r = ws.client.post("/team/invites", json={"email": " New.Person@Acme.com ", "role": "Agent"}, headers=ws.h)
    assert r.status_code == 201 and r.json()["email"] == "new.person@acme.com" and r.json()["status"] == "Invited"
    team = ws.client.get("/team", headers=ws.h).json()
    assert [i["email"] for i in team["invites"]] == ["new.person@acme.com"]
    assert any(e["action"] == "Invited a teammate" for e in audit_lines(ws, type="team")["entries"])
    again = ws.client.post("/team/invites", json={"email": "new.person@acme.com", "role": "Manager"}, headers=ws.h)
    assert again.status_code == 409 and error_code(again) == "already_invited"


def test_invites_are_checked(ws):
    assert ws.client.post("/team/invites", json={"email": "nobody", "role": "Agent"}, headers=ws.h).status_code == 422
    assert ws.client.post("/team/invites", json={"email": "x@acme.com", "role": "Boss"}, headers=ws.h).status_code == 422
    assert ws.client.post("/team/invites", json={"email": "owner@acme.com", "role": "Agent"}, headers=ws.h).status_code == 409
    _, manager = ws.member("manager", "m@acme.com")
    assert ws.client.post("/team/invites", json={"email": "x@acme.com", "role": "Agent"}, headers=manager).status_code == 403


def test_an_invited_person_joins_with_a_confirmed_email(ws, auth, make_user):
    ws.client.post("/team/invites", json={"email": "newbie@acme.com", "role": "Manager"}, headers=ws.h)
    newbie = make_user("newbie@acme.com")
    me = ws.client.get("/me", headers=auth(newbie, email="newbie@acme.com", email_verified=True)).json()
    assert [(c["name"], c["role"]) for c in me["companies"]] == [("Acme Mart", "manager")]
    team = ws.client.get("/team", headers=ws.h).json()
    assert team["invites"] == [] and {m["name"] for m in team["members"]} == {"Olivia Owner", "Newbie"}
    assert [m["role"] for m in team["members"] if m["name"] == "Newbie"] == ["Manager"]
    assert any(e["action"] == "Joined the team" for e in audit_lines(ws, type="team")["entries"])


def test_an_unconfirmed_email_does_not_join_the_company(ws, auth, make_user):
    ws.client.post("/team/invites", json={"email": "newbie@acme.com", "role": "Admin"}, headers=ws.h)
    impostor = make_user("newbie@acme.com")
    me = ws.client.get("/me", headers=auth(impostor, email="newbie@acme.com")).json()
    assert me["companies"] == []
    assert len(ws.client.get("/team", headers=ws.h).json()["invites"]) == 1
    assert ws.client.get("/workspace", headers=auth(impostor, ws.company_id, email="newbie@acme.com")).status_code == 403


def test_the_invited_person_can_start_straight_in_the_workspace_call(ws, auth, make_user):
    ws.client.post("/team/invites", json={"email": "direct@acme.com", "role": "Viewer"}, headers=ws.h)
    u = make_user("direct@acme.com")
    r = ws.client.get("/workspace", headers=auth(u, email="direct@acme.com", email_verified=True))
    assert r.status_code == 200 and r.json()["me"]["role"] == "Viewer"


def test_cancelling_an_invite(ws):
    inv = ws.client.post("/team/invites", json={"email": "gone@acme.com", "role": "Agent"}, headers=ws.h).json()
    assert ws.client.delete(f"/team/invites/{inv['id']}", headers=ws.h).status_code == 204
    assert ws.client.get("/team", headers=ws.h).json()["invites"] == []
    assert ws.client.delete(f"/team/invites/{inv['id']}", headers=ws.h).status_code == 404


def test_changing_a_role_is_audited(ws):
    uid, _ = ws.member("agent", "a@acme.com")
    r = ws.client.patch(f"/team/members/{uid}", json={"role": "Manager"}, headers=ws.h)
    assert r.status_code == 200 and r.json()["role"] == "Manager"
    assert any(e["action"] == "Changed a role" and "Agent to Manager" in e["detail"] for e in audit_lines(ws, type="team")["entries"])
    assert ws.client.patch(f"/team/members/{uid}", json={"role": "Boss"}, headers=ws.h).status_code == 422
    assert ws.client.patch(f"/team/members/{uuid.uuid4()}", json={"role": "Agent"}, headers=ws.h).status_code == 404


def test_the_last_admin_cannot_be_demoted_or_removed(ws):
    r = ws.client.patch(f"/team/members/{ws.owner}", json={"role": "Agent"}, headers=ws.h)
    assert r.status_code == 409 and error_code(r) == "last_admin"
    r = ws.client.delete(f"/team/members/{ws.owner}", headers=ws.h)
    assert r.status_code == 409 and error_code(r) == "last_admin"
    second, second_h = ws.member("admin", "second@acme.com")
    assert ws.client.patch(f"/team/members/{ws.owner}", json={"role": "Agent"}, headers=ws.h).status_code == 200
    r = ws.client.delete(f"/team/members/{second}", headers=second_h)  # the owner is now an agent, so the second admin is the only one left
    assert r.status_code == 409 and error_code(r) == "last_admin"


def test_making_the_owner_an_admin_keeps_them_the_owner(ws):
    r = ws.client.patch(f"/team/members/{ws.owner}", json={"role": "Admin"}, headers=ws.h)
    assert r.status_code == 200 and r.json()["role"] == "Admin"
    assert sql("select role from company_members where user_id = :u", u=ws.owner)[0][0] == "owner"


def test_renaming_a_teammate_must_stay_unique(ws):
    a, _ = ws.member("agent", "a@acme.com")
    b, _ = ws.member("agent", "b@acme.com")
    assert ws.client.patch(f"/team/members/{a}", json={"name": "Anita"}, headers=ws.h).json()["name"] == "Anita"
    r = ws.client.patch(f"/team/members/{b}", json={"name": "anita"}, headers=ws.h)
    assert r.status_code == 409 and error_code(r) == "name_taken"


def test_removing_a_teammate_frees_up_their_conversations(ws):
    uid, agent = ws.member("agent", "a@acme.com")
    ws.send(DELIVERY)
    ref = ws.inbox()["messages"][0]["id"]
    assert ws.client.post(f"/inbox/messages/{ref}/assign", json={"owner_id": str(uid)}, headers=ws.h).status_code == 200
    assert ws.client.delete(f"/team/members/{uid}", headers=ws.h).status_code == 204
    m = ws.by_ref(ref)
    assert m["owner"] is None
    assert ws.client.get("/inbox/messages", headers=agent).status_code == 403  # they are out of the company now


def test_the_removed_person_keeps_no_access(ws):
    uid, agent = ws.member("agent", "a@acme.com")
    ws.client.delete(f"/team/members/{uid}", headers=ws.h)
    assert ws.client.get("/workspace", headers=agent).status_code == 403


def test_everyone_can_see_the_team_but_only_admins_change_it(ws):
    uid, agent = ws.member("agent", "a@acme.com")
    assert ws.client.get("/team", headers=agent).status_code == 200
    assert ws.client.patch(f"/team/members/{uid}", json={"role": "Admin"}, headers=agent).status_code == 403
    assert ws.client.delete(f"/team/members/{uid}", headers=agent).status_code == 403


# ---- alerts: what the team did about them ------------------------------------------------------------------

def test_acknowledge_snooze_and_clear(ws):
    r = ws.client.put("/alerts/states/critical-waiting", json={"status": "snoozed", "count": 3, "until_ms": 1893456000000}, headers=ws.h)
    assert r.json() == {"key": "critical-waiting", "status": "snoozed", "count": 3, "until": 1893456000000}
    ws.client.put("/alerts/states/critical-waiting", json={"status": "acknowledged", "count": 4}, headers=ws.h)
    states = ws.client.get("/workspace", headers=ws.h).json()["alerts"]["states"]
    assert states == {"critical-waiting": {"status": "acknowledged", "count": 4, "until": None}}
    assert ws.client.delete("/alerts/states/critical-waiting", headers=ws.h).status_code == 204
    assert ws.client.get("/workspace", headers=ws.h).json()["alerts"]["states"] == {}
    assert ws.client.put("/alerts/states/x", json={"status": "ignored"}, headers=ws.h).status_code == 422
    assert ws.client.put("/alerts/states/bad key!", json={"status": "snoozed"}, headers=ws.h).status_code == 422


def test_alert_states_are_per_company(ws, auth, make_user):
    ws.client.put("/alerts/states/fraud-flags", json={"status": "resolved", "count": 1}, headers=ws.h)
    other = make_user("o@zeta.com")
    c = ws.client.post("/companies", json={"name": "Zeta"}, headers=auth(other, email="o@zeta.com")).json()
    h = auth(other, uuid.UUID(c["id"]), email="o@zeta.com")
    assert ws.client.get("/workspace", headers=h).json()["alerts"]["states"] == {}


def test_signal_owner_status_and_notes(ws):
    uid, _ = ws.member("agent", "a@acme.com")
    sql("update company_members set display_name = 'Asha' where user_id = :u", u=uid)
    r = ws.client.put("/signals/late-window", json={"owner_id": str(uid), "status": "Investigating"}, headers=ws.h)
    assert r.status_code == 200, r.text
    assert r.json()["owner"] == "Asha" and r.json()["status"] == "Investigating"
    n = ws.client.post("/signals/late-window/notes", json={"text": "  Courier says a strike  "}, headers=ws.h)
    assert n.status_code == 201 and n.json()["text"] == "Courier says a strike" and n.json()["by"] == "Olivia Owner"
    got = ws.client.get("/workspace", headers=ws.h).json()["alerts"]["signals"]["late-window"]
    assert got["owner"] == "Asha" and got["status"] == "Investigating" and len(got["notes"]) == 1
    cleared = ws.client.put("/signals/late-window", json={"owner_id": None}, headers=ws.h).json()
    assert cleared["owner"] is None and cleared["status"] == "Investigating"  # status untouched


def test_a_signal_can_be_acknowledged_before_anyone_investigates(ws):
    """The Alerts screen has four statuses. 'Acknowledged' means someone has seen it but has not started yet."""
    r = ws.client.put("/signals/late-window", json={"status": "Acknowledged"}, headers=ws.h)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "Acknowledged"
    assert ws.client.get("/workspace", headers=ws.h).json()["alerts"]["signals"]["late-window"]["status"] == "Acknowledged"


def test_notes_on_a_signal_without_an_owner_still_show(ws):
    ws.client.post("/signals/late-window/notes", json={"text": "first look"}, headers=ws.h)
    got = ws.client.get("/workspace", headers=ws.h).json()["alerts"]["signals"]["late-window"]
    assert got["owner"] is None and got["status"] == "Open" and got["notes"][0]["text"] == "first look"


def test_signals_reject_unknown_issues_people_and_empty_notes(ws, make_user):
    assert ws.client.put("/signals/not-an-issue", json={"status": "Open"}, headers=ws.h).status_code == 404
    assert ws.client.post("/signals/not-an-issue/notes", json={"text": "x"}, headers=ws.h).status_code == 404
    stranger = make_user("s@elsewhere.com")
    r = ws.client.put("/signals/late-window", json={"owner_id": str(stranger)}, headers=ws.h)
    assert r.status_code == 422 and error_code(r) == "unknown_member"
    assert ws.client.post("/signals/late-window/notes", json={"text": "   "}, headers=ws.h).status_code == 422
    assert ws.client.put("/signals/late-window", json={"status": "Closed"}, headers=ws.h).status_code == 422


def test_investigations_are_numbered_per_company(ws):
    a = ws.client.post("/investigations", json={"cluster_id": "late-window"}, headers=ws.h).json()
    b = ws.client.post("/investigations", json={"cluster_id": "late-window", "title": "Why so late?"}, headers=ws.h).json()
    assert (a["id"], b["id"]) == ("INV-101", "INV-102")
    assert a["title"].startswith("Investigate: ") and b["title"] == "Why so late?" and a["status"] == "open"
    listed = ws.client.get("/workspace", headers=ws.h).json()["alerts"]["investigations"]
    assert [i["id"] for i in listed] == ["INV-102", "INV-101"]
    assert ws.client.post("/investigations", json={"cluster_id": "nope"}, headers=ws.h).status_code == 404


def test_what_happened_after_an_action(ws):
    o = ws.client.post("/outcomes", json={"alert": "Late deliveries", "cluster_id": "late-window", "action": "Paused Hub A", "before": "12%"}, headers=ws.h)
    assert o.status_code == 201 and o.json()["result"] == "Measuring" and o.json()["after"].startswith("Measuring")
    oid = o.json()["id"]
    done = ws.client.patch(f"/outcomes/{oid}", json={"after": "6%", "result": "Improved"}, headers=ws.h)
    assert done.status_code == 200 and done.json()["after"] == "6%" and done.json()["result"] == "Improved"
    assert ws.client.patch(f"/outcomes/{oid}", json={"after": "6%", "result": "Great"}, headers=ws.h).status_code == 422
    assert ws.client.patch(f"/outcomes/{uuid.uuid4()}", json={"after": "1", "result": "Worse"}, headers=ws.h).status_code == 404
    assert ws.client.post("/outcomes", json={"alert": "x", "cluster_id": "nope", "action": "y"}, headers=ws.h).status_code == 404


def test_only_managers_and_admins_work_on_alerts(ws):
    _, agent = ws.member("agent", "a@acme.com")
    _, viewer = ws.member("viewer", "v@acme.com")
    for h in (agent, viewer):
        assert ws.client.put("/alerts/states/k", json={"status": "snoozed"}, headers=h).status_code == 403
        assert ws.client.put("/signals/late-window", json={"status": "Open"}, headers=h).status_code == 403
        assert ws.client.post("/investigations", json={"cluster_id": "late-window"}, headers=h).status_code == 403
        assert ws.client.post("/outcomes", json={"alert": "a", "action": "b"}, headers=h).status_code == 403
        assert ws.client.get("/workspace", headers=h).json()["alerts"]["states"] == {}  # reading is fine


# ---- audit trail -------------------------------------------------------------------------------------------------

def test_the_audit_trail_can_be_searched_and_paged(ws):
    for n in (60, 70, 80):
        put(ws, "/settings/minConfidence", n)
    ws.client.post("/team/invites", json={"email": "x@acme.com", "role": "Agent"}, headers=ws.h)
    everything = audit_lines(ws)
    assert everything["total"] >= 5 and set(everything["types"]) == {"message", "alert", "settings", "team", "security", "export"}
    assert everything["entries"][0]["action"] == "Invited a teammate"  # newest first
    assert audit_lines(ws, type="settings")["total"] == 3
    assert audit_lines(ws, q="REVIEW THRESHOLD")["total"] == 3
    assert audit_lines(ws, actor="Olivia Owner", type="team")["total"] >= 1
    assert audit_lines(ws, actor="Nobody")["total"] == 0
    page = audit_lines(ws, limit=2, offset=1)
    assert len(page["entries"]) == 2 and page["total"] == everything["total"]
    assert audit_lines(ws, since_days=1)["total"] == everything["total"]


def test_exports_are_recorded(ws):
    r = ws.client.post("/audit/export", json={"action": "Exported the audit trail", "detail": "CSV, 12 rows"}, headers=ws.h)
    assert r.status_code == 201
    e = audit_lines(ws, type="export")["entries"][0]
    assert e["action"] == "Exported the audit trail" and e["detail"] == "CSV, 12 rows"


def test_only_managers_and_admins_read_the_audit_trail(ws):
    _, agent = ws.member("agent", "a@acme.com")
    _, manager = ws.member("manager", "m@acme.com")
    assert ws.client.get("/audit", headers=agent).status_code == 403
    assert ws.client.get("/audit", headers=manager).status_code == 200
    assert ws.client.post("/audit/export", json={"action": "Exported"}, headers=agent).status_code == 201  # anyone who can see data may export it


def test_each_company_sees_only_its_own_audit_trail(ws, auth, make_user):
    other = make_user("o@zeta.com")
    c = ws.client.post("/companies", json={"name": "Zeta"}, headers=auth(other, email="o@zeta.com")).json()
    h = auth(other, uuid.UUID(c["id"]), email="o@zeta.com")
    mine = ws.client.get("/audit", headers=h).json()
    assert [e["action"] for e in mine["entries"]] == ["Created the workspace"] and mine["entries"][0]["detail"] == "Zeta"


def test_the_audit_trail_cannot_be_edited(ws):
    with pytest.raises(Exception, match="(?i)audit"):
        sql("update audit_log set action = 'x' where company_id = :c", c=ws.company_id)


# ---- who can read what straight from the database (browsers use Supabase directly for these) -----------------

def test_a_browser_reads_only_its_own_companys_workflow_rows(ws, auth, make_user, run_as):
    ws.send(DELIVERY)
    ref = ws.inbox()["messages"][0]["id"]
    ws.client.post(f"/inbox/messages/{ref}/reply", json={"text": "Sorry for the wait"}, headers=ws.h)
    ws.client.post(f"/inbox/messages/{ref}/notes", json={"text": "called the hub"}, headers=ws.h)
    ws.member("agent", "a@acme.com")
    other = make_user("o@zeta.com")
    ws.client.post("/companies", json={"name": "Zeta"}, headers=auth(other, email="o@zeta.com"))
    for table in ("message_replies", "message_notes", "message_activity"):
        assert run_as(f"select count(*) from {table}", user_id=other)[0][0] == 0, table
    member_id = sql("select user_id from company_members where role = 'agent' and company_id = :c", c=ws.company_id)[0][0]
    for table in ("message_replies", "message_notes", "message_activity"):
        assert run_as(f"select count(*) from {table}", user_id=member_id)[0][0] >= 1, table


@pytest.mark.parametrize("table", [
    "channel_connections", "audit_log", "company_settings", "company_invites", "issue_clusters", "ops_snapshots",
    "alert_states", "signal_states", "signal_notes", "investigations", "outcomes", "outbound_events", "company_counters",
])
def test_private_tables_cannot_be_read_from_a_browser(ws, table, run_as):
    with pytest.raises(Exception, match="(?i)permission denied"):
        run_as(f"select count(*) from {table}", user_id=ws.owner)
    with pytest.raises(Exception, match="(?i)permission denied"):
        run_as(f"select count(*) from {table}", role="anon")


@pytest.mark.parametrize("table", ["message_replies", "message_notes", "message_activity"])
def test_browsers_cannot_write_the_workflow_tables(ws, table, run_as):
    with pytest.raises(Exception, match="(?i)permission denied|row-level security"):
        run_as(f"delete from {table}", user_id=ws.owner)
    with pytest.raises(Exception, match="(?i)permission denied|row-level security"):
        run_as(f"update {table} set company_id = company_id", user_id=ws.owner)
    with pytest.raises(Exception, match="(?i)permission denied|row-level security"):
        run_as(f"select count(*) from {table}", role="anon")


def test_browsers_cannot_change_a_conversation_directly(ws, run_as):
    ws.send(DELIVERY)
    with pytest.raises(Exception, match="(?i)permission denied|row-level security"):
        run_as("update messages set status = 'resolved'", user_id=ws.owner)
    with pytest.raises(Exception, match="(?i)permission denied|row-level security"):
        run_as("delete from messages", user_id=ws.owner)
