import hashlib
import hmac
import json

from fastapi.testclient import TestClient

from app.main import app
from app.idempotency import get_idempotency_store

client = TestClient(app)
SECRET = "test-secret"


def _sign(body: bytes, secret: str = SECRET) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def _post(event: dict, signature: str | None = None):
    body = json.dumps(event).encode()
    headers = {"Content-Type": "application/json"}
    headers["X-Signature"] = signature if signature is not None else _sign(body)
    return client.post("/api/v1/webhooks/crm", content=body, headers=headers)


def _event(event_id: str, email: str = "webhook-lead@example.org", **overrides):
    lead = {
        "email": email, "first_name": "Ada", "last_name": "Lovelace", "company": "Analytical Co",
        "job_title": "Director of Sales", "company_size": 300, "source": "webhook", "engagement_score": 6,
    }
    lead.update(overrides)
    return {"event_id": event_id, "lead": lead}


def test_valid_signed_event_creates_lead():
    response = _post(_event("evt-create-1"))
    assert response.status_code == 200
    assert response.json()["status"] == "processed"


def test_bad_signature_is_rejected():
    response = _post(_event("evt-bad-sig"), signature="sha256=deadbeef")
    assert response.status_code == 401


def test_missing_signature_is_rejected():
    body = json.dumps(_event("evt-no-sig")).encode()
    response = client.post("/api/v1/webhooks/crm", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 401


def test_repeated_event_is_processed_once():
    event = _event("evt-repeat-1", email="repeat-lead@example.org")
    first = _post(event)
    second = _post(event)
    assert first.json()["status"] == "processed"
    assert second.json()["status"] == "duplicate"
    leads = client.get("/api/v1/leads?limit=200").json()
    assert sum(1 for lead in leads if lead["email"] == "repeat-lead@example.org") == 1


def test_event_for_existing_email_updates_lead():
    _post(_event("evt-update-1", email="update-lead@example.org", engagement_score=1))
    _post(_event("evt-update-2", email="update-lead@example.org", engagement_score=9))
    leads = client.get("/api/v1/leads?limit=200").json()
    matches = [lead for lead in leads if lead["email"] == "update-lead@example.org"]
    assert len(matches) == 1
    assert matches[0]["engagement_score"] == 9


def test_invalid_payload_is_rejected():
    response = _post({"event_id": "evt-invalid", "lead": {"email": "not-an-email"}})
    assert response.status_code == 422


def test_failed_event_can_be_retried():
    store = get_idempotency_store()
    key = "crm-event:evt-retry-after-failure"
    assert store.claim(key) is True       # simulate an earlier attempt that claimed the key
    store.release(key)                    # ...and then failed, releasing it
    response = _post(_event("evt-retry-after-failure", email="retry-lead@example.org"))
    assert response.json()["status"] == "processed"
