import logging
import time
from typing import Callable, Protocol

import httpx

from app.config import settings
from app.models import Lead

logger = logging.getLogger(__name__)

HUBSPOT_BASE_URL = "https://api.hubapi.com"
MAX_ATTEMPTS = 4


class CRMAdapter(Protocol):
    def sync_lead(self, lead: Lead) -> None: ...


class LoggingCRMAdapter:
    """Safe default adapter. Makes no external calls."""

    def sync_lead(self, lead: Lead) -> None:
        logger.info("CRM sync requested for lead_id=%s email=%s", lead.id, lead.email)


class HubSpotCRMAdapter:
    """Upserts a HubSpot contact by email. Retries on 429 and 5xx responses."""

    def __init__(
        self,
        token: str,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = httpx.Client(
            base_url=HUBSPOT_BASE_URL,
            transport=transport,
            timeout=10,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )
        self._sleep = sleep

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            response = self._client.request(method, path, **kwargs)
            if response.status_code == 429 or response.status_code >= 500:
                if attempt == MAX_ATTEMPTS:
                    response.raise_for_status()
                delay = _retry_delay(response, attempt)
                logger.warning("HubSpot returned %s, retrying in %.1fs", response.status_code, delay)
                self._sleep(delay)
                continue
            response.raise_for_status()
            return response
        raise RuntimeError("unreachable")

    def sync_lead(self, lead: Lead) -> None:
        properties = {
            "email": lead.email,
            "firstname": lead.first_name,
            "lastname": lead.last_name,
            "company": lead.company,
            "jobtitle": lead.job_title,
        }
        search = self._request(
            "POST",
            "/crm/v3/objects/contacts/search",
            json={
                "filterGroups": [{"filters": [{"propertyName": "email", "operator": "EQ", "value": lead.email}]}],
                "limit": 1,
            },
        )
        results = search.json().get("results", [])
        if results:
            self._request("PATCH", f"/crm/v3/objects/contacts/{results[0]['id']}", json={"properties": properties})
        else:
            self._request("POST", "/crm/v3/objects/contacts", json={"properties": properties})


def _retry_delay(response: httpx.Response, attempt: int) -> float:
    retry_after = response.headers.get("Retry-After")
    try:
        delay = float(retry_after) if retry_after is not None else float(2**attempt)
    except ValueError:
        delay = float(2**attempt)
    return min(delay, 30.0)


def get_crm_adapter() -> CRMAdapter:
    if settings.crm_adapter == "hubspot":
        if not settings.hubspot_access_token:
            raise RuntimeError("HUBSPOT_ACCESS_TOKEN is required when CRM_ADAPTER=hubspot")
        return HubSpotCRMAdapter(settings.hubspot_access_token)
    return LoggingCRMAdapter()
