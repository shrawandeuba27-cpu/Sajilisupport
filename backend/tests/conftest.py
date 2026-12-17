import json
import os
import uuid
from pathlib import Path

import pytest

# Settings are read when `app` is first imported, so set them before anything imports app.
# DATABASE_URL is always overwritten: the tests must never touch the database in your .env.
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
os.environ["DATABASE_URL"] = TEST_DATABASE_URL or "postgresql://test:test@127.0.0.1:1/test"
os.environ["SUPABASE_URL"] = "https://testproj.supabase.co"
os.environ["SUPABASE_JWT_SECRET"] = "legacy-test-secret-0123456789abcdef0123456789abcdef"
os.environ["SUPABASE_JWKS_URL"] = ""
os.environ["SUPABASE_PUBLISHABLE_KEY"] = ""
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ["DANGER_KEYWORDS"] = "fraud,hacked,unauthorized,scam,stolen"
os.environ["MODEL_PATH"] = "models/no-such-model-for-tests.joblib"

from fastapi.testclient import TestClient  # noqa: E402
from jwt import PyJWKClient  # noqa: E402

from app.core import security  # noqa: E402
from app.core.database import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services import classifier  # noqa: E402
from tests.helpers import jwks_for, make_token, new_ec_key  # noqa: E402

SQL_DIR = Path(__file__).parent / "sql"
MIGRATIONS = sorted((Path(__file__).parents[1] / "supabase" / "migrations").glob("*.sql"))


def run_script(sql: str) -> None:
    raw = engine.raw_connection()
    try:
        cursor = raw.cursor()
        cursor.execute(sql)  # no parameters, so % and : in SQL are left alone
        raw.commit()
    finally:
        raw.close()


@pytest.fixture(scope="session")
def database():
    """A throwaway Postgres with a stand-in for Supabase's auth schema, plus the real migration."""
    if not TEST_DATABASE_URL:
        pytest.skip("Set TEST_DATABASE_URL to a throwaway local Postgres to run the database tests (see README).")
    if "supabase" in TEST_DATABASE_URL.lower():
        pytest.exit("TEST_DATABASE_URL looks like a Supabase database. These tests wipe the database: refusing.", returncode=2)
    with engine.connect() as conn:
        is_supabase = conn.exec_driver_sql(
            "select exists (select 1 from pg_roles where rolname in ('supabase_admin', 'supabase_auth_admin'))"
        ).scalar()
    if is_supabase:
        pytest.exit("That database is a real Supabase project. These tests wipe the database: refusing.", returncode=2)

    run_script(
        "drop publication if exists supabase_realtime; drop schema if exists public cascade; "
        "drop schema if exists auth cascade; create schema public;"
    )
    run_script((SQL_DIR / "supabase_stub.sql").read_text())
    for migration in MIGRATIONS:
        run_script(migration.read_text())
    yield


@pytest.fixture
def db_clean(database):
    run_script(
        """
        do $$
        declare t text;
        begin
          for t in select tablename from pg_tables where schemaname = 'public' loop
            execute format('truncate table public.%I cascade', t);
          end loop;
        end $$;
        delete from auth.users;
        """
    )


@pytest.fixture(scope="session")
def signing_key():
    return new_ec_key()


@pytest.fixture(autouse=True)
def fake_supabase_keys(monkeypatch, signing_key):
    """Serve our own public key where the app would fetch Supabase's JWKS."""
    security.jwks_client.cache_clear()
    monkeypatch.setattr(PyJWKClient, "fetch_data", lambda self: jwks_for(signing_key))
    yield
    security.jwks_client.cache_clear()


@pytest.fixture(autouse=True)
def stub_classifier():
    classifier.load_model.cache_clear()
    yield
    classifier.load_model.cache_clear()


@pytest.fixture
def client(db_clean):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_user(database):
    def _make(email: str | None = None) -> uuid.UUID:
        user_id = uuid.uuid4()
        with engine.begin() as conn:
            conn.exec_driver_sql("insert into auth.users (id, email) values (%s, %s)", (user_id, email or f"{user_id}@example.com"))
        return user_id

    return _make


@pytest.fixture
def auth(signing_key):
    def _auth(user_id: uuid.UUID, company_id: uuid.UUID | None = None, **token_kwargs) -> dict:
        headers = {"Authorization": f"Bearer {make_token(signing_key, user_id, **token_kwargs)}"}
        if company_id:
            headers["X-Company-Id"] = str(company_id)
        return headers

    return _auth


@pytest.fixture
def run_as():
    """Run SQL the way Supabase does for a browser: as the `authenticated` (or `anon`) role
    with the user's id in the request claims. Everything is rolled back afterwards."""

    def _run(sql: str, params=(), user_id: uuid.UUID | None = None, role: str = "authenticated"):
        raw = engine.raw_connection()
        try:
            cursor = raw.cursor()
            cursor.execute(f"set local role {role}")
            if user_id:
                cursor.execute("select set_config('request.jwt.claims', %s, true)", (json.dumps({"sub": str(user_id)}),))
            cursor.execute(sql, params)
            return cursor.fetchall() if cursor.description else None
        finally:
            raw.rollback()
            raw.close()

    return _run


# ---- helpers for the workspace tests ---------------------------------------------------------------
class Workspace:
    """A company with an owner, and a way to add teammates in any role."""

    def __init__(self, client, auth, make_user):
        self.client, self._auth, self._make_user = client, auth, make_user
        self.owner = make_user("owner@acme.com")
        created = client.post("/companies", json={"name": "Acme Mart", "your_name": "Olivia Owner"}, headers=auth(self.owner, email="owner@acme.com"))
        assert created.status_code == 201, created.text
        self.company_id = uuid.UUID(created.json()["id"])
        self.h = auth(self.owner, self.company_id, email="owner@acme.com")

    def member(self, role: str, email: str | None = None):
        """Add a teammate directly in the database. Returns (user_id, headers)."""
        user = self._make_user(email)
        with engine.begin() as conn:
            conn.exec_driver_sql("insert into company_members (company_id, user_id, role) values (%s, %s, %s)", (self.company_id, user, role))
        return user, self._auth(user, self.company_id, email=email or "x@example.com")

    def send(self, text: str, headers=None, **extra):
        """Put a message through the same pipeline a channel would use (POST /classify)."""
        r = self.client.post("/classify", json={"text": text, **extra}, headers=headers or self.h)
        assert r.status_code in (200, 201), r.text
        return r.json()

    def inbox(self, headers=None, **params):
        r = self.client.get("/inbox/messages", params=params, headers=headers or self.h)
        assert r.status_code == 200, r.text
        return r.json()

    def by_ref(self, ref: str, headers=None):
        r = self.client.get(f"/inbox/messages/{ref}", headers=headers or self.h)
        assert r.status_code == 200, r.text
        return r.json()


@pytest.fixture
def ws(client, auth, make_user):
    return Workspace(client, auth, make_user)


@pytest.fixture
def newest_ref(ws):
    """The MSG-ref of the newest message, looked up the way the screens do."""

    def _ref() -> str:
        return ws.inbox()["messages"][0]["id"]

    return _ref
