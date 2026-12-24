import json

from celery import Celery
from sqlalchemy import select

from app.config import settings
from app.crm import get_crm_adapter
from app.database import SessionLocal
from app.enrichment import enrich
from app.models import Lead
from app.scoring import score_lead

celery_app = Celery("gtm", broker=settings.celery_broker_url, backend=settings.celery_result_backend)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_acks_late=True,
)


@celery_app.task(name="app.worker.enrich_lead", autoretry_for=(Exception,), retry_backoff=True, retry_kwargs={"max_retries": 3})
def enrich_lead(lead_id: int) -> dict:
    db = SessionLocal()
    try:
        lead = db.scalar(select(Lead).where(Lead.id == lead_id))
        if lead is None:
            return {"status": "not_found", "lead_id": lead_id}
        # Re-running this task recomputes the same rule-based fields, so repeats are safe.
        enrichment = enrich(
            email=lead.email,
            company=lead.company,
            job_title=lead.job_title,
            company_size=lead.company_size,
        )
        lead.enrichment_data = json.dumps(enrichment)
        lead.lead_score = score_lead(
            job_title=lead.job_title,
            company_size=lead.company_size,
            email=lead.email,
            engagement_score=lead.engagement_score,
        )
        db.commit()
        get_crm_adapter().sync_lead(lead)
        return {"status": "enriched", "lead_id": lead_id, "lead_score": lead.lead_score}
    finally:
        db.close()
