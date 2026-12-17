"""Check that the frontend and this backend are pointed at each other.

    python -m scripts.check_link                       # reads ../frontend/.env.local and your backend .env
    python -m scripts.check_link --api http://localhost:8000 --frontend ../frontend

Start the backend first (uvicorn app.main:app --reload). It only reads and sends one harmless
preflight request; it never changes anything. Each line says OK, NOTE or FAIL and what to do.

It catches the three mistakes that make a connected app look broken:
  * the frontend has no VITE_API_URL, so it silently runs in demo mode
  * the backend does not list the address the browser uses in CORS_ORIGINS (the browser says
    "blocked by CORS" and nothing else)
  * the frontend logs in with one Supabase project and the backend checks logins against another
    (every request answers 401 and you land back on the login page)
"""

import argparse
import base64
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

from app.core.config import settings

failures = 0
BACKEND_ROOT = Path(__file__).resolve().parents[1]


def line(status: str, message: str, hint: str = "") -> None:
    global failures
    if status == "FAIL":
        failures += 1
    print(f"[{status:<4}] {message}")
    if hint:
        print(f"         -> {hint}")


def read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        key, _, value = raw.partition("=")
        values[key.strip()] = value.strip().strip("\"'")
    return values


def frontend_env(folder: Path) -> dict[str, str]:
    # Vite reads .env and then lets .env.local win, so do the same.
    return {**read_env_file(folder / ".env"), **read_env_file(folder / ".env.local")}


def same_url(a: str, b: str) -> bool:
    return a.strip().rstrip("/").lower() == b.strip().rstrip("/").lower()


def request(url: str, method: str = "GET", headers: dict | None = None):
    req = urllib.request.Request(url, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=8) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def jwt_role(key: str) -> str | None:
    """The `role` claim of an old-style (JWT) Supabase key, without verifying it. None if it is not a JWT."""
    parts = key.split(".")
    if len(parts) != 3:
        return None
    try:
        payload = parts[1] + "=" * (-len(parts[1]) % 4)
        return json.loads(base64.urlsafe_b64decode(payload)).get("role")
    except (ValueError, json.JSONDecodeError):
        return None


def check_frontend_env(env: dict[str, str]) -> str | None:
    """Returns the login mode the frontend will use ('supabase' or 'dev'), or None if it cannot log in."""
    api = env.get("VITE_API_URL", "").strip()
    if not api:
        line("FAIL", "VITE_API_URL is empty: the frontend is in DEMO mode and never calls this backend",
             "Put VITE_API_URL=http://localhost:8000 in frontend/.env.local, then restart `npm run dev`.")
        return None
    line("OK", f"Frontend will call {api}")

    url = env.get("VITE_SUPABASE_URL", "").strip()
    key = (env.get("VITE_SUPABASE_PUBLISHABLE_KEY") or env.get("VITE_SUPABASE_ANON_KEY") or "").strip()
    dev = env.get("VITE_DEV_AUTH_URL", "").strip()
    if url and key:
        if key.startswith("sb_secret_") or jwt_role(key) == "service_role":
            line("FAIL", "The frontend has a SECRET Supabase key", "Anyone who opens the site could read it. Use the publishable (anon) key. Rotate the secret one in Supabase.")
        if not same_url(url, settings.supabase_url):
            line("FAIL", f"Frontend logs in with {url} but the backend checks logins from {settings.supabase_url or '(SUPABASE_URL empty)'}",
                 "They must be the same Supabase project, or every request answers 401. Fix VITE_SUPABASE_URL or SUPABASE_URL.")
        else:
            line("OK", "Frontend and backend use the same Supabase project")
        return "supabase"
    if dev:
        if not same_url(dev, settings.supabase_url):
            line("FAIL", f"Frontend logs in at {dev} but the backend checks logins from {settings.supabase_url or '(SUPABASE_URL empty)'}",
                 "For the local stand-in login both must be http://127.0.0.1:54330.")
        else:
            line("OK", "Frontend and backend both use the local stand-in login")
        return "dev"
    line("FAIL", "The frontend has no login set up",
         "Set VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY (or VITE_DEV_AUTH_URL for local testing) in frontend/.env.local.")
    return None


def check_health(api: str) -> bool:
    try:
        status, _, body = request(f"{api}/health")
    except Exception as exc:  # noqa: BLE001
        line("FAIL", f"Cannot reach the backend at {api}: {getattr(exc, 'reason', exc)}", "Start it: uvicorn app.main:app --reload (in the backend folder).")
        return False
    if status != 200:
        line("FAIL", f"{api}/health answered HTTP {status}")
        return False
    line("OK", f"Backend answers at {api} (classifier: {json.loads(body).get('classifier', '?')})")
    return True


def check_cors(api: str, origins: list[str]) -> None:
    for index, origin in enumerate(origins):
        try:
            status, headers, _ = request(
                f"{api}/workspace",
                method="OPTIONS",
                headers={"Origin": origin, "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "authorization,x-company-id"},
            )
        except Exception as exc:  # noqa: BLE001
            line("FAIL", f"Preflight from {origin} failed: {getattr(exc, 'reason', exc)}")
            continue
        allowed = {k.lower(): v for k, v in headers.items()}.get("access-control-allow-origin")
        if status == 200 and allowed in (origin, "*"):
            line("OK", f"The backend accepts browser calls from {origin}")
        elif index == 0:
            line("FAIL", f"The backend refuses browser calls from {origin}",
                 f"Add it to CORS_ORIGINS in the backend .env (comma separated), then restart uvicorn. Now: {settings.cors_origins}")
        else:
            line("NOTE", f"The backend refuses browser calls from {origin}",
                 "Only matters if you open the app at that address. Open it at the first address instead, or add this one to CORS_ORIGINS.")


def check_login_is_enforced(api: str) -> None:
    status, _, _ = request(f"{api}/me")
    if status == 401:
        line("OK", "Routes need a login (GET /me without a token answers 401)")
    else:
        line("FAIL", f"GET /me without a token answered HTTP {status}, expected 401")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", help="backend address; default is VITE_API_URL from the frontend env")
    parser.add_argument("--frontend", default=str(BACKEND_ROOT.parent / "frontend"), help="the frontend folder")
    parser.add_argument("--origin", default="http://localhost:5173", help="the address you open the app at")
    args = parser.parse_args()

    folder = Path(args.frontend)
    if not folder.is_dir():
        line("FAIL", f"Frontend folder not found: {folder}", "Pass --frontend <path>.")
        return 1
    env = frontend_env(folder)
    check_frontend_env(env)

    api = (args.api or env.get("VITE_API_URL", "") or "http://localhost:8000").strip().rstrip("/")
    if check_health(api):
        origins = [args.origin]
        alt = args.origin.replace("localhost", "127.0.0.1") if "localhost" in args.origin else args.origin.replace("127.0.0.1", "localhost")
        origins.append(alt)
        check_cors(api, origins)
        check_login_is_enforced(api)

    print("\nThe two sides are linked." if not failures else f"\n{failures} problem(s) to fix.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
