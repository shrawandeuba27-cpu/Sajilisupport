from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All settings come from environment variables or the .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"

    # Supabase Postgres connection string (Project > Connect). Required.
    database_url: str

    # https://<project-ref>.supabase.co  (Project Settings > API). Used to check
    # the login tokens that Supabase Auth hands to the frontend.
    supabase_url: str = ""
    # Only if the default JWKS address below does not work for your project.
    supabase_jwks_url: str = ""
    # Only if the JWKS address returns 401: the publishable key (sb_publishable_...) is
    # sent as the `apikey` header. It is public by design, unlike the secret key.
    supabase_publishable_key: str = ""
    # Only for older projects that still sign tokens with the legacy shared secret
    # (HS256). Leave empty on projects that use the newer signing keys (ES256/RS256).
    supabase_jwt_secret: str = ""

    # Browser origins allowed to call this API, comma separated.
    cors_origins: str = "http://localhost:5173"

    # A pending team invite is claimed when the invited email signs in. By default only if Supabase says that
    # email address is confirmed. Turn off only if your Supabase project does not send confirmation emails.
    invites_require_verified_email: bool = True

    danger_keywords: str = "fraud,hacked,unauthorized,scam,stolen"

    # --- Connected channels and partner API (see README "Channels") ---
    # Fernet key that encrypts channel tokens and signing secrets before they are stored.
    # Create one: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    secret_key: str = ""
    # One Meta app serves every company's WhatsApp / Messenger / Instagram connection.
    meta_app_id: str = ""
    meta_app_secret: str = ""
    meta_verify_token: str = ""
    meta_graph_version: str = "v23.0"
    # PROVISIONAL: TikTok's messaging docs could not be confirmed (see docs/CHANNELS.md).
    tiktok_client_secret: str = ""
    # Seconds a signed partner request stays valid, and how long an old signing secret keeps working after rotation.
    timestamp_tolerance: int = 300
    secret_overlap_seconds: int = 86400
    # The public https address of THIS API, shown to people when they set up webhooks.
    public_base_url: str = ""

    # Where `python -m ml.train` saves the trained model and where /classify loads it from.
    # Relative paths are relative to the backend folder.
    model_path: str = "models/sajilo_baseline.joblib"

    @field_validator("database_url")
    @classmethod
    def pin_psycopg2_driver(cls, value: str) -> str:
        # Supabase hands out postgresql:// URLs. Newer SQLAlchemy versions pick a
        # different driver for that prefix, so name psycopg2 explicitly.
        value = value.strip()
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg2://" + value[len(prefix):]
        return value

    @property
    def auth_issuer(self) -> str:
        return f"{self.supabase_url.rstrip('/')}/auth/v1" if self.supabase_url else ""

    @property
    def jwks_url(self) -> str:
        if self.supabase_jwks_url:
            return self.supabase_jwks_url
        return f"{self.auth_issuer}/.well-known/jwks.json" if self.auth_issuer else ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]

    @property
    def danger_keyword_list(self) -> list[str]:
        return [w.strip().lower() for w in self.danger_keywords.split(",") if w.strip()]


settings = Settings()
