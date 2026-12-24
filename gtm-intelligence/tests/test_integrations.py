import httpx
import pytest

from app import enrichment
from app.config import settings
from app.crm import HubSpotCRMAdapter
from app.models import Lead


def _lead(**overrides):
    values = dict(id=1, email="ada@example.org", first_name="Ada", last_name="Lovelace",
                  company="Analytical Co", job_title="Director", company_size=300)
    values.update(overrides)
    return Lead(**values)


def test_hubspot_creates_contact_when_none_exists():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"results": []})
        return httpx.Response(201, json={"id": "123"})

    adapter = HubSpotCRMAdapter("token", transport=httpx.MockTransport(handler), sleep=lambda s: None)
    adapter.sync_lead(_lead())
    assert calls[-1] == ("POST", "/crm/v3/objects/contacts")


def test_hubspot_updates_existing_contact():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"results": [{"id": "456"}]})
        return httpx.Response(200, json={"id": "456"})

    adapter = HubSpotCRMAdapter("token", transport=httpx.MockTransport(handler), sleep=lambda s: None)
    adapter.sync_lead(_lead())
    assert calls[-1] == ("PATCH", "/crm/v3/objects/contacts/456")


def test_hubspot_retries_after_rate_limit_then_succeeds():
    attempts = {"search": 0}
    waits = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search"):
            attempts["search"] += 1
            if attempts["search"] == 1:
                return httpx.Response(429, headers={"Retry-After": "3"})
            return httpx.Response(200, json={"results": []})
        return httpx.Response(201, json={"id": "789"})

    adapter = HubSpotCRMAdapter("token", transport=httpx.MockTransport(handler), sleep=waits.append)
    adapter.sync_lead(_lead())
    assert attempts["search"] == 2
    assert waits == [3.0]


def test_hubspot_gives_up_after_max_attempts():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    adapter = HubSpotCRMAdapter("token", transport=httpx.MockTransport(handler), sleep=lambda s: None)
    with pytest.raises(httpx.HTTPStatusError):
        adapter.sync_lead(_lead())


def test_enrichment_is_rule_based_without_api_key(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    result = enrichment.enrich(email="a@acme.io", company="Acme", job_title="VP", company_size=1200)
    assert result["company_size_band"] == "enterprise"
    assert "account_summary" not in result


def test_enrichment_uses_claude_summary_when_configured(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-api-key"] == "test-key"
        return httpx.Response(200, json={"content": [{"type": "text", "text": "VP-level sales leader at Acme."}]})

    result = enrichment.enrich(
        email="a@acme.io", company="Acme", job_title="VP", company_size=1200,
        transport=httpx.MockTransport(handler),
    )
    assert result["account_summary"] == "VP-level sales leader at Acme."
    assert result["source"] == "rule_based_plus_claude"


def test_enrichment_falls_back_when_claude_fails(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    result = enrichment.enrich(
        email="a@acme.io", company="Acme", job_title="VP", company_size=1200,
        transport=httpx.MockTransport(handler),
    )
    assert result["source"] == "local_rule_based_enrichment"
    assert "account_summary" not in result
