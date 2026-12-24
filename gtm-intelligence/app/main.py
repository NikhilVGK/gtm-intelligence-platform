from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, engine, get_db
from app.models import Lead
from app.schemas import LeadCreate, LeadRead, LeadUpdate
from app.scoring import score_lead
from app.webhooks import router as webhook_router
from app.worker import enrich_lead

Base.metadata.create_all(bind=engine)
app = FastAPI(title=settings.app_name, version="1.1.0", description="Lead operations and GTM workflow API")
app.include_router(webhook_router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/v1/leads", response_model=LeadRead, status_code=status.HTTP_201_CREATED)
def create_lead(payload: LeadCreate, db: Session = Depends(get_db)):
    data = payload.model_dump()
    data["email"] = str(payload.email).lower().strip()
    data["lead_score"] = score_lead(job_title=data["job_title"], company_size=data["company_size"], email=data["email"], engagement_score=data["engagement_score"])
    lead = Lead(**data)
    db.add(lead)
    try:
        db.commit()
        db.refresh(lead)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A lead with this email already exists")
    return lead


@app.get("/api/v1/leads", response_model=list[LeadRead])
def list_leads(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    return list(db.scalars(select(Lead).order_by(Lead.id.desc()).limit(limit).offset(offset)))


@app.get("/api/v1/leads/{lead_id}", response_model=LeadRead)
def get_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead


@app.patch("/api/v1/leads/{lead_id}", response_model=LeadRead)
def update_lead(lead_id: int, payload: LeadUpdate, db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(lead, key, value)
    lead.lead_score = score_lead(job_title=lead.job_title, company_size=lead.company_size, email=lead.email, engagement_score=lead.engagement_score)
    db.commit()
    db.refresh(lead)
    return lead


@app.post("/api/v1/leads/{lead_id}/enrich", status_code=status.HTTP_202_ACCEPTED)
def queue_enrichment(lead_id: int, db: Session = Depends(get_db)):
    if not db.get(Lead, lead_id):
        raise HTTPException(status_code=404, detail="Lead not found")
    task = enrich_lead.delay(lead_id)
    return {"message": "Enrichment queued", "task_id": task.id, "lead_id": lead_id}
