"""Check that this backend is correctly linked to your Supabase project.

    python -m scripts.check_supabase

Run it after filling in .env and applying the SQL migration. It prints one line per check
and tells you what to fix. It only reads; it never changes anything.
"""

import json
import sys
import urllib.error
import urllib.request

from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine
from app.services.classifier import classifier_kind, model_path

TABLES = ("companies", "company_members", "messages", "corrections")
failures = 0


def line(status: str, message: str, hint: str = "") -> None:
    global failures
    if status == "FAIL":
        failures += 1
    print(f"[{status:<4}] {message}")
    if hint:
        print(f"         -> {hint}")


def check_settings() -> None:
    if settings.supabase_url.startswith("https://") and ".supabase.co" in settings.supabase_url:
        line("OK", f"SUPABASE_URL is {settings.supabase_url}")
    elif settings.supabase_url:
        line("NOTE", f"SUPABASE_URL is {settings.supabase_url} (not a supabase.co address; fine for a custom domain or the local Supabase CLI)")
    else:
        line("FAIL", "SUPABASE_URL is not set", "Supabase > Project Settings > API > Project URL, into .env")


def check_database() -> bool:
    try:
        with engine.connect() as conn:
            who, version = conn.execute(text("select current_user, split_part(version(), ' ', 2)")).one()
    except Exception as exc:  # noqa: BLE001  (we want to show any connection problem)
        reason = str(getattr(exc, "orig", exc)).strip().splitlines()[0]
        hint = "Check DATABASE_URL: password (special characters must be URL-encoded), host and port."
        if "unreachable" in reason.lower() or "could not translate" in reason.lower():
            hint = "The direct connection (db.<ref>.supabase.co) is IPv6-only on many networks. Use the Session pooler string from Supabase > Connect instead."
        line("FAIL", f"Cannot connect to the database: {reason}", hint)
        return False
    line("OK", f"Connected to PostgreSQL {version} as '{who}'")
    return True


def check_schema() -> None:
    with engine.connect() as conn:
        found = {
            row.relname: row.relrowsecurity
            for row in conn.execute(
                text(
                    "select c.relname, c.relrowsecurity from pg_class c join pg_namespace n on n.oid = c.relnamespace "
                    "where n.nspname = 'public' and c.relkind = 'r' and c.relname = any(:names)"
                ),
                {"names": list(TABLES)},
            )
        }
        missing = [t for t in TABLES if t not in found]
        if missing:
            line("FAIL", f"Tables missing: {', '.join(missing)}", "Run supabase/migrations/20261114000000_init.sql in the Supabase SQL Editor.")
            return
        line("OK", "All 4 tables exist")
        no_rls = [t for t, enabled in found.items() if not enabled]
        if no_rls:
            line("FAIL", f"Row level security is OFF on: {', '.join(no_rls)}", "Re-run the migration; browsers could read other companies' data.")
        else:
            line("OK", "Row level security is on for every table")

        realtime = conn.execute(
            text("select 1 from pg_publication_tables where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'messages'")
        ).first()
        line("OK" if realtime else "NOTE", "messages is published to Realtime" if realtime else "messages is not in the Realtime publication (Live Inbox live updates will not work until it is)")

        members = conn.execute(text("select count(*) from public.company_members")).scalar_one()
        line("NOTE", f"{members} company membership(s) so far")


def check_jwks() -> None:
    url = settings.jwks_url
    if not url:
        return
    request = urllib.request.Request(url, headers={"apikey": settings.supabase_publishable_key} if settings.supabase_publishable_key else {})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            keys = json.load(response).get("keys", [])
    except urllib.error.HTTPError as exc:
        hint = "If it says 401, put your publishable key (sb_publishable_...) in SUPABASE_PUBLISHABLE_KEY." if exc.code == 401 else "Check SUPABASE_URL, or set SUPABASE_JWKS_URL."
        line("FAIL", f"Key endpoint {url} answered HTTP {exc.code}", hint)
        return
    except Exception as exc:  # noqa: BLE001
        line("FAIL", f"Cannot reach {url}: {exc}", "Check SUPABASE_URL and your internet connection.")
        return
    algorithms = sorted({k.get("alg", "?") for k in keys})
    if keys:
        line("OK", f"Supabase publishes {len(keys)} signing key(s) ({', '.join(algorithms)}): logins will be checked with them")
    elif settings.supabase_jwt_secret:
        line("OK", "No public signing keys listed; logins will be checked with SUPABASE_JWT_SECRET (legacy HS256)")
    else:
        line("FAIL", "No public signing keys listed, and SUPABASE_JWT_SECRET is empty", "This project may still use the legacy secret: copy it from Project Settings > JWT Keys into SUPABASE_JWT_SECRET, or switch the project to the new signing keys.")


def check_classifier() -> None:
    try:
        kind = classifier_kind()
    except Exception as exc:  # noqa: BLE001
        line("FAIL", f"Model file at {model_path()} cannot be used: {exc}")
        return
    if kind == "trained_model":
        line("OK", f"Trained model loaded from {model_path()}")
        import sklearn
        from app.services.classifier import load_model

        saved_with = str(load_model().get("sklearn_version", ""))
        if saved_with and saved_with != sklearn.__version__:
            line("NOTE", f"The model was saved with scikit-learn {saved_with} but {sklearn.__version__} is installed",
                 f"It still loads, but pickles are only guaranteed on the version that saved them: pip install scikit-learn=={saved_with} (or retrain).")
    else:
        line("NOTE", "No trained model yet: /classify uses the keyword stub", "Train one with: python -m ml.train --data data/<your labeled>.csv")


def main() -> int:
    check_settings()
    if check_database():
        check_schema()
    check_jwks()
    check_classifier()
    print("\nAll good." if not failures else f"\n{failures} problem(s) to fix.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
