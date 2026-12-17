"""What a partner gets back about each message, and the signed callback to their own server."""

import json
import logging
import time
import uuid

import httpx
from sqlalchemy import func

from app.channels import http
from app.channels.connections import active_secrets
from app.channels.security import sign_enterprise
from app.channels.urlcheck import check_callback_url
from app.core.database import SessionLocal
from app.models.channels import ChannelConnection, OutboundEvent
from app.models.message import Message
from app.services.ui import urgency_title

log = logging.getLogger("sajilo.partner")


def partner_result(message: Message, min_confidence: int) -> dict:
    confidence = float(message.confidence_score or 0)
    return {
        "ref": f"MSG-{message.number}",
        "category": message.ui_category,
        "supportCategory": getattr(message.predicted_category, "value", message.predicted_category),
        "urgency": urgency_title(message.predicted_urgency),
        "team": message.team,
        "confidence": round(confidence, 2),
        "needsReview": confidence * 100 < min_confidence,
        "safetyOverride": bool(message.safety_override_triggered),
        "issue": message.issue_id,
    }


def deliver_callback(connection_id: str, message_id: uuid.UUID, payload: dict, sleep=None, attempts: int = 3) -> None:
    """POST a signed result to the partner's own endpoint. Retries on 5xx and network errors.
    Runs after the partner's request has been answered, in its own database session.
    The partner verifies it exactly like we verify them: same header names, same scheme."""
    with SessionLocal() as db:
        conn = db.get(ChannelConnection, connection_id)
        if conn is None or not conn.callback_url or conn.status != "active":
            return
        event = OutboundEvent(company_id=conn.company_id, connection_id=conn.id, message_id=message_id, kind="callback", status="pending")
        db.add(event)
        try:
            db.commit()
        except Exception:  # the message was deleted in the meantime
            db.rollback()
            return

        def finish(status: str, error: str | None) -> None:
            event.status, event.error, event.updated_at = status, error, func.now()
            db.commit()

        problem = check_callback_url(conn.callback_url)
        if problem:
            return finish("failed", problem)
        secrets = active_secrets(conn)
        if not secrets:
            return finish("failed", "no signing secret available")
        raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
        error = "unknown"
        for i in range(attempts):
            ts = str(int(time.time()))
            headers = {
                "Content-Type": "application/json",
                "X-Sajilo-Timestamp": ts,
                "X-Sajilo-Signature": ", ".join(sign_enterprise(s, ts, raw) for s in secrets),
                "Idempotency-Key": str(payload.get("id", "")),
            }
            event.attempts = i + 1
            try:
                r = http.get_client().post(conn.callback_url, content=raw, headers=headers)
                if r.status_code < 300:
                    return finish("delivered", None)
                error = f"your server answered {r.status_code}"
                if r.status_code < 500:  # their side rejected it; retrying will not help
                    return finish("failed", error)
            except httpx.HTTPError as exc:
                error = f"could not connect ({type(exc).__name__})"
            if i < attempts - 1:
                (sleep or time.sleep)(2**i)
        finish("failed", error)
