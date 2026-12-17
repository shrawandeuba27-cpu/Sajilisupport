"""A stand-in for Supabase Auth, for LOCAL TESTING ONLY.

    python -m scripts.dev_auth_server            # listens on 127.0.0.1:54330

What it does:
  * GET  /auth/v1/.well-known/jwks.json   the public key, exactly where Supabase serves its own
  * POST /dev/login   {"email": "..."}    makes the user if needed and returns a signed login token

Use it to run the real backend and the real frontend on your laptop before you have a Supabase project:

    SUPABASE_URL=http://127.0.0.1:54330 uvicorn app.main:app          # backend
    VITE_DEV_AUTH_URL=http://127.0.0.1:54330 npm run dev              # frontend

The key is made fresh each time the server starts, so restarting it logs everybody out.
It needs a local database with the `auth.users` table (tests/sql/supabase_stub.sql makes one).
It refuses to run if ENVIRONMENT=production or if the database looks like a real Supabase project.
"""

import json
import os
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import jwt
import psycopg2
from cryptography.hazmat.primitives.asymmetric import ec

from app.core.config import settings

HOST, PORT = "127.0.0.1", int(os.environ.get("DEV_AUTH_PORT", "54330"))
KID = "dev-auth-key"
KEY = ec.generate_private_key(ec.SECP256R1())
JWK = jwt.algorithms.ECAlgorithm.to_jwk(KEY.public_key(), as_dict=True)
JWK.update({"kid": KID, "alg": "ES256", "use": "sig"})
ISSUER = f"http://{HOST}:{PORT}/auth/v1"


def _dsn() -> str:
    return settings.database_url.replace("postgresql+psycopg2://", "postgresql://", 1)


def user_for(email: str) -> uuid.UUID:
    conn = psycopg2.connect(_dsn())
    try:
        with conn, conn.cursor() as cur:
            cur.execute("select id from auth.users where lower(email) = lower(%s)", (email,))
            row = cur.fetchone()
            if row:
                return uuid.UUID(str(row[0]))
            new_id = uuid.uuid4()
            cur.execute("insert into auth.users (id, email) values (%s, %s)", (str(new_id), email))
            return new_id
    finally:
        conn.close()


def make_token(user_id: uuid.UUID, email: str) -> str:
    now = int(time.time())
    claims = {
        "sub": str(user_id), "aud": "authenticated", "iss": ISSUER, "role": "authenticated", "email": email,
        "is_anonymous": False, "iat": now, "exp": now + 3600, "user_metadata": {"email_verified": True},
    }
    return jwt.encode(claims, KEY, algorithm="ES256", headers={"kid": KID})


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: dict):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "content-type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self._send(204, {})

    def do_GET(self):
        if self.path == "/auth/v1/.well-known/jwks.json":
            return self._send(200, {"keys": [JWK]})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/dev/login":
            return self._send(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            email = str(json.loads(self.rfile.read(length) or b"{}").get("email", "")).strip().lower()
        except (ValueError, json.JSONDecodeError):
            return self._send(400, {"error": "send JSON like {\"email\": \"you@example.com\"}"})
        if "@" not in email or len(email) > 200:
            return self._send(400, {"error": "that does not look like an email address"})
        user_id = user_for(email)
        self._send(200, {"access_token": make_token(user_id, email), "expires_in": 3600, "user": {"id": str(user_id), "email": email}})

    def log_message(self, fmt, *args):  # quiet
        pass


def main() -> None:
    if os.environ.get("ENVIRONMENT", settings.environment).lower() == "production":
        sys.exit("dev_auth_server refuses to run when ENVIRONMENT=production.")
    if "supabase.co" in settings.database_url or "supabase.com" in settings.database_url:
        sys.exit("dev_auth_server refuses to run against a Supabase database.")
    print(f"Dev auth server on http://{HOST}:{PORT}  (issuer {ISSUER})")
    print(f"Run the backend with SUPABASE_URL=http://{HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
