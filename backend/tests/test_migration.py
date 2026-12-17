"""Upgrading a database that already holds data from the first version (init migration only)."""

import os
import uuid

import psycopg2
import pytest

from tests.conftest import MIGRATIONS, SQL_DIR, TEST_DATABASE_URL

DB = "sajilo_migration_check"


@pytest.fixture
def upgraded(database):
    if not TEST_DATABASE_URL:
        pytest.skip("needs TEST_DATABASE_URL")
    admin = psycopg2.connect(TEST_DATABASE_URL)
    admin.autocommit = True
    cur = admin.cursor()
    cur.execute(f"drop database if exists {DB}")
    cur.execute(f"create database {DB}")
    base, _, _ = TEST_DATABASE_URL.rpartition("/")
    conn = psycopg2.connect(f"{base}/{DB}")
    conn.autocommit = True
    c = conn.cursor()
    c.execute((SQL_DIR / "supabase_stub.sql").read_text())
    c.execute(MIGRATIONS[0].read_text())  # the first version only

    company_a, company_b, user = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    c.execute("insert into auth.users (id, email) values (%s, 'old@acme.com')", (user,))
    c.execute("insert into companies (id, name, slug) values (%s, 'Old Acme', 'old-acme'), (%s, 'Old Beta', 'old-beta')", (company_a, company_b))
    c.execute("insert into company_members (company_id, user_id, role) values (%s, %s, 'owner')", (company_a, user))
    rows = [
        (company_a, "order late", "delivery_delay", "high", 0.9, "Delivery", False, "2026-01-01T10:00:00Z"),
        (company_a, "someone hacked me", "fraud_alert", "critical", 0.95, "Fraud", True, "2026-01-02T10:00:00Z"),
        (company_a, "refund kaha", "refund_request", "medium", 0.7, "Refunds", False, "2026-01-03T10:00:00Z"),
        (company_b, "hello", "general_question", "low", 0.4, "Customer Care", False, "2026-01-01T09:00:00Z"),
    ]
    for r in rows:
        c.execute(
            "insert into messages (company_id, raw_text, predicted_category, predicted_urgency, confidence_score, routed_team, safety_override_triggered, created_at) "
            "values (%s, %s, %s, %s, %s, %s, %s, %s)", r)
    c.execute("insert into corrections (message_id, company_id, original_category, corrected_category, corrected_by) "
              "select id, company_id, predicted_category, 'wheres_my_order', %s from messages where raw_text = 'order late'", (user,))

    try:
        c.execute(MIGRATIONS[1].read_text())  # the upgrade
        yield c, company_a, company_b, user
    finally:
        conn.close()
        cur.execute(f"select pg_terminate_backend(pid) from pg_stat_activity where datname = '{DB}'")
        cur.execute(f"drop database if exists {DB}")
        admin.close()


def test_old_messages_get_numbers_in_the_order_they_arrived_and_the_counter_continues(upgraded):
    c, a, b, _ = upgraded
    c.execute("select number, raw_text from messages where company_id = %s order by number", (a,))
    assert c.fetchall() == [(1001, "order late"), (1002, "someone hacked me"), (1003, "refund kaha")]
    c.execute("select number from messages where company_id = %s", (b,))
    assert c.fetchall() == [(1001,)]
    c.execute("insert into messages (company_id, raw_text) values (%s, 'new one') returning number", (a,))
    assert c.fetchone()[0] == 1004


def test_old_messages_get_a_product_category_status_and_the_default_channel(upgraded):
    c, a, _, _ = upgraded
    c.execute("select raw_text, ui_category::text, status, channel from messages where company_id = %s order by raw_text", (a,))
    got = {r[0]: r[1:4] for r in c.fetchall()}
    assert got["order late"] == ("Order", "new", "Marketplace API")  # it was corrected before the upgrade
    assert got["someone hacked me"][0] == "Fraud-Safety"
    assert got["refund kaha"][0] == "Refund"


def test_old_messages_remember_their_first_answer_and_start_with_no_owner_or_replies(upgraded):
    c, a, _, _ = upgraded
    c.execute("select original_ui_category::text, original_urgency, owner_user_id, first_reply_at, escalated, fraud_status from messages where raw_text = 'someone hacked me'")
    row = c.fetchone()
    assert row[0] is None and row[1] is None  # nobody changed it, so there is no earlier answer to remember
    assert row[2] is None and row[3] is None and row[4] is False
    c.execute("select count(*) from message_replies")
    assert c.fetchone()[0] == 0


def test_an_old_correction_is_applied_and_the_first_answer_is_remembered(upgraded):
    c, a, _, _ = upgraded
    c.execute("select corrected_category::text, original_ui_category, corrected_ui_category from corrections")
    assert c.fetchall() == [("wheres_my_order", "Delivery", "Order")]
    c.execute("select corrected, ui_category::text, original_ui_category::text, predicted_category::text, predicted_urgency::text, original_urgency from messages where raw_text = 'order late'")
    assert c.fetchone() == (True, "Order", "Delivery", "wheres_my_order", "high", None)
    c.execute("select count(*) from messages where corrected")
    assert c.fetchone()[0] == 1


def test_old_members_get_a_name_and_the_new_roles_are_allowed(upgraded):
    c, a, _, user = upgraded
    c.execute("select display_name, email from company_members where user_id = %s", (user,))
    name, email = c.fetchone()
    assert name and email == "old@acme.com"
    c.execute("update company_members set role = 'manager' where user_id = %s", (user,))


def test_upgrading_twice_is_not_needed_but_the_text_and_number_stay_locked(upgraded):
    c, a, _, _ = upgraded
    with pytest.raises(psycopg2.Error):
        c.execute("update messages set raw_text = 'edited' where company_id = %s", (a,))
    with pytest.raises(psycopg2.Error):
        c.execute("update messages set number = 5 where company_id = %s", (a,))
