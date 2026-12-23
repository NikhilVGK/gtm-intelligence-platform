import json
from celery import Celery
from sqlalchemy import select
from app.config import settings
from app.database import SessionLocal
from app.models import Lead
from app.crm import get_crm_adapter

celery_app = Celery("gtm", broker=settings.celery_broker_url, backend=settings.celery_result_backend)
celery_app.conf.update(task_serializer="json", accept_content=["json"], result_serializer="json", task_acks_late=True)

@celery_app.task(name="app.worker.enrich_lead", autoretry_for=(Exception,), retry_backoff=True, retry_kwargs={"max_retries": 3})
def enrich_lead(lead_id: int) -> dict:
    db = SessionLocal()
    try:
        lead = db.scalar(select(Lead).where(Lead.id == lead_id))
        if lead is None:
            return {"status": "not_found", "lead_id": lead_id}
        # Deterministic demo enrichment: no external data is fabricated or scraped.
        enrichment = {
            "company_domain": lead.email.rsplit("@", 1)[-1],
            "company_size_band": "enterprise" if lead.company_size >= 1000 else "mid_market" if lead.company_size >= 50 else "small_or_unknown",
            "source": "local_rule_based_enrichment",
        }
        lead.enrichment_data = json.dumps(enrichment)
        lead.lead_score = __import__("app.scoring", fromlist=["score_lead"]).score_lead(
            job_title=lead.job_title, company_size=lead.company_size,
            email=lead.email, engagement_score=lead.engagement_score
        )
        db.commit()
        get_crm_adapter().sync_lead(lead)
        return {"status": "enriched", "lead_id": lead_id, "lead_score": lead.lead_score}
    finally:
        db.close()
