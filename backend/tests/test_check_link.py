"""scripts/check_link.py: the helpers that decide whether the frontend and backend point at each other.
No database or running server needed."""

import base64
import json

from scripts import check_link


def fake_jwt(payload: dict) -> str:
    encode = lambda obj: base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")  # noqa: E731
    return f"{encode({'alg': 'HS256'})}.{encode(payload)}.signature"


def test_urls_that_differ_only_by_case_or_a_trailing_slash_are_the_same_project():
    assert check_link.same_url("https://abc.supabase.co/", "https://ABC.supabase.co")
    assert not check_link.same_url("https://abc.supabase.co", "https://xyz.supabase.co")
    assert not check_link.same_url("http://localhost:54330", "")


def test_the_secret_key_is_recognised_so_it_can_be_kept_out_of_the_browser():
    assert check_link.jwt_role(fake_jwt({"role": "service_role"})) == "service_role"
    assert check_link.jwt_role(fake_jwt({"role": "anon"})) == "anon"
    assert check_link.jwt_role("sb_publishable_abc123") is None  # new-style keys are not JWTs
    assert check_link.jwt_role("a.b.c") is None  # looks like a JWT, is not one


def test_vite_env_files_are_read_the_way_vite_reads_them(tmp_path):
    (tmp_path / ".env").write_text("VITE_API_URL=http://old:1\nVITE_DEV_AUTH_URL=\"http://127.0.0.1:54330\"\n# comment\n")
    (tmp_path / ".env.local").write_text("VITE_API_URL=http://localhost:8000\n")
    env = check_link.frontend_env(tmp_path)
    assert env["VITE_API_URL"] == "http://localhost:8000"  # .env.local wins
    assert env["VITE_DEV_AUTH_URL"] == "http://127.0.0.1:54330"  # quotes are dropped


def test_a_missing_env_file_is_an_empty_environment_not_a_crash(tmp_path):
    assert check_link.frontend_env(tmp_path) == {}
