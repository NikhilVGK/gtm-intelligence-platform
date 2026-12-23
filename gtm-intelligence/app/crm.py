import logging
from typing import Protocol
from app.models import Lead

logger = logging.getLogger(__name__)

class CRMAdapter(Protocol):
    def sync_lead(self, lead: Lead) -> None: ...

class LoggingCRMAdapter:
    """Safe default adapter. Replace with a provider SDK adapter when configured."""
    def sync_lead(self, lead: Lead) -> None:
        logger.info("CRM sync requested for lead_id=%s email=%s", lead.id, lead.email)

def get_crm_adapter() -> CRMAdapter:
    # Keeps local development deterministic and avoids pretending an external CRM is connected.
    return LoggingCRMAdapter()
