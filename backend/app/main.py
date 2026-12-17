import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.core.config import settings
from app.routers import account, alerts, audit, channels, classify, inbox, messages, settings as settings_router, sources, team, workspace
from app.channels.http import close_client
from app.services.classifier import classifier_kind, load_model

log = logging.getLogger("sajilo")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Fail at startup, with a clear message, rather than at the first request.
    if not settings.supabase_url:
        raise RuntimeError("SUPABASE_URL is not set. Copy it from Supabase > Project Settings > API into .env.")
    load_model()  # raises if a model file exists but is broken
    log.info("Classifier in use: %s", classifier_kind())
    yield
    close_client()


app = FastAPI(
    title="SajiloSupport API",
    description="Classifies mixed Nepali/Hindi/English support messages and routes them to the right team. Data lives in Supabase; logins are Supabase Auth.",
    version="0.3.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,  # the token travels in the Authorization header, not a cookie
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Company-Id"],
)

app.include_router(account.router)
app.include_router(classify.router)
app.include_router(messages.router)
for _router in (workspace, inbox, settings_router, team, audit, alerts, sources, channels):
    app.include_router(_router.router)


@app.exception_handler(OperationalError)
async def database_down(request: Request, exc: OperationalError):
    # Wrong DATABASE_URL, paused Supabase project, network problem... Log the real error
    # on the server, and give the caller something short that does not leak details.
    log.error("Database error: %s", exc.orig)
    return JSONResponse(
        status_code=503,
        content={"detail": {"code": "database_unavailable", "message": "The database is not reachable right now."}},
    )


@app.get("/health")
def health():
    """No login needed. `classifier` says whether the trained model or the keyword stub is active."""
    return {"status": "ok", "classifier": classifier_kind()}
