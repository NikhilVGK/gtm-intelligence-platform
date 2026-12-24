import hashlib
import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.idempotency import get_idempotency_store
from app.models import Lead
from app.schemas import WebhookEvent
from app.scoring import score_lead

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])


def verify_signature(body: bytes, signature: str | None) -> None:
    if not settings.webhook_secret:
        raise HTTPException(status_code=503, detail="Webhook receiver is not configured")
    expected = "sha256=" + hmac.new(settings.webhook_secret.encode(), body, hashlib.sha256).hexdigest()
    if not signature or not hmac.compare_digest(expected, signature):
        raise HTTPException(status_code=401, detail="Invalid signature")


@router.post("/crm")
async def crm_webhook(
    request: Request,
    x_signature: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    body = await request.body()
    verify_signature(body, x_signature)

    try:
        event = WebhookEvent.model_validate_json(body)
    except ValidationError:
        raise HTTPException(status_code=422, detail="Invalid event payload")

    # Each event is processed once. A repeat delivery returns 200 without changing data.
    store = get_idempotency_store()
    key = f"crm-event:{event.event_id}"
    if not store.claim(key):
        return {"status": "duplicate", "event_id": event.event_id}

    try:
        email = str(event.lead.email).lower().strip()
        data = event.lead.model_dump()
        data["email"] = email
        lead = db.scalar(select(Lead).where(Lead.email == email))
        if lead is None:
            data["lead_score"] = score_lead(
                job_title=data["job_title"], company_size=data["company_size"],
                email=email, engagement_score=data["engagement_score"],
            )
            lead = Lead(**data)
            db.add(lead)
        else:
            for field, value in data.items():
                if field != "email":
                    setattr(lead, field, value)
            lead.lead_score = score_lead(
                job_title=lead.job_title, company_size=lead.company_size,
                email=lead.email, engagement_score=lead.engagement_score,
            )
        db.commit()
        lead_id = lead.id
    except Exception:
        db.rollback()
        store.release(key)  # allow the sender to retry this event
        raise

    return {"status": "processed", "event_id": event.event_id, "lead_id": lead_id}
