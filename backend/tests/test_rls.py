"""Row level security and the other guarantees the SQL migration gives, tested on a real
Postgres by acting as Supabase's `authenticated` and `anon` roles."""

import uuid

import psycopg2.errors as pg
import pytest
from sqlalchemy import text

from app.core.database import engine


@pytest.fixture
def two_companies(db_clean, make_user):
    """alice is in company A, bob in company B, carol in neither. One message each."""
    alice, bob, carol = make_user("alice@a.com"), make_user("bob@b.com"), make_user("carol@c.com")
    company_a, company_b = uuid.uuid4(), uuid.uuid4()
    message_a, message_b = uuid.uuid4(), uuid.uuid4()
    with engine.begin() as conn:
        conn.exec_driver_sql("insert into companies (id, name, slug) values (%s, 'A', 'a'), (%s, 'B', 'b')", (company_a, company_b))
        conn.exec_driver_sql("insert into company_members (company_id, user_id, role) values (%s, %s, 'owner'), (%s, %s, 'owner')", (company_a, alice, company_b, bob))
        conn.exec_driver_sql(
            "insert into messages (id, company_id, raw_text, predicted_category, predicted_urgency) values "
            "(%s, %s, 'message of A', 'refund_request', 'high'), (%s, %s, 'message of B', 'delivery_delay', 'low')",
            (message_a, company_a, message_b, company_b),
        )
        conn.exec_driver_sql(
            "insert into corrections (message_id, company_id, original_category, corrected_category) values (%s, %s, 'refund_request', 'general_question')",
            (message_a, company_a),
        )
    return dict(alice=alice, bob=bob, carol=carol, company_a=company_a, company_b=company_b, message_a=message_a, message_b=message_b)


def test_members_read_only_their_own_companys_rows(two_companies, run_as):
    t = two_companies
    assert [r[0] for r in run_as("select raw_text from messages", user_id=t["alice"])] == ["message of A"]
    assert [r[0] for r in run_as("select raw_text from messages", user_id=t["bob"])] == ["message of B"]
    assert [r[0] for r in run_as("select name from companies", user_id=t["alice"])] == ["A"]
    assert len(run_as("select 1 from corrections", user_id=t["alice"])) == 1
    assert run_as("select 1 from corrections", user_id=t["bob"]) == []
    assert [r[0] for r in run_as("select company_id from company_members", user_id=t["alice"])] == [t["company_a"]]


def test_a_user_in_no_company_sees_nothing(two_companies, run_as):
    for table in ("messages", "companies", "company_members", "corrections"):
        assert run_as(f"select 1 from {table}", user_id=two_companies["carol"]) == []


def test_logged_out_visitors_cannot_read_at_all(two_companies, run_as):
    for table in ("messages", "companies", "company_members", "corrections"):
        with pytest.raises(pg.InsufficientPrivilege):
            run_as(f"select 1 from {table}", role="anon")


@pytest.mark.parametrize(
    "statement",
    [
        "insert into messages (company_id, raw_text) values ('{a}', 'sneaky')",
        "update messages set routed_team = 'x'",
        "delete from messages",
        "insert into companies (name, slug) values ('x', 'x')",
        "insert into company_members (company_id, user_id) values ('{a}', '{me}')",
        "insert into corrections (message_id, company_id) values ('{m}', '{a}')",
    ],
)
def test_browsers_cannot_write_anything(two_companies, run_as, statement):
    t = two_companies
    sql = statement.format(a=t["company_a"], me=t["alice"], m=t["message_a"])
    with pytest.raises(pg.InsufficientPrivilege):
        run_as(sql, user_id=t["alice"])


def test_the_backend_role_is_not_held_back_by_rls(two_companies):
    with engine.connect() as conn:
        assert conn.execute(text("select count(*) from messages")).scalar_one() == 2


def test_original_text_and_owner_of_a_message_cannot_change(two_companies):
    t = two_companies
    with pytest.raises(Exception, match="raw_text is never edited"):
        with engine.begin() as conn:
            conn.execute(text("update messages set raw_text = 'x' where id = :id"), {"id": t["message_a"]})
    with pytest.raises(Exception, match="company_id cannot change"):
        with engine.begin() as conn:
            conn.execute(text("update messages set company_id = :b where id = :id"), {"b": t["company_b"], "id": t["message_a"]})
    with engine.begin() as conn:  # other columns can change
        conn.execute(text("update messages set routed_team = 'Security' where id = :id"), {"id": t["message_a"]})


def test_a_correction_cannot_point_at_another_companys_message(two_companies):
    t = two_companies
    with pytest.raises(Exception, match="corrections_message_company_fkey"):
        with engine.begin() as conn:
            conn.execute(
                text("insert into corrections (message_id, company_id) values (:m, :c)"),
                {"m": t["message_a"], "c": t["company_b"]},
            )


def test_labels_outside_the_taxonomy_are_rejected_by_the_database(two_companies):
    t = two_companies
    with pytest.raises(Exception, match="support_category_check"):
        with engine.begin() as conn:
            conn.execute(text("update messages set predicted_category = 'made_up' where id = :id"), {"id": t["message_a"]})
    with pytest.raises(Exception, match="support_urgency_check"):
        with engine.begin() as conn:
            conn.execute(text("update messages set predicted_urgency = 'urgent' where id = :id"), {"id": t["message_a"]})


def test_messages_are_published_for_realtime(database):
    with engine.connect() as conn:
        published = conn.execute(text("select tablename from pg_publication_tables where pubname = 'supabase_realtime'")).scalars().all()
    assert "messages" in published


def test_deleting_a_company_removes_its_messages_and_corrections(two_companies):
    t = two_companies
    with engine.begin() as conn:
        conn.execute(text("delete from companies where id = :id"), {"id": t["company_a"]})
        assert conn.execute(text("select count(*) from messages")).scalar_one() == 1
        assert conn.execute(text("select count(*) from corrections")).scalar_one() == 0
