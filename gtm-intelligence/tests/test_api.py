from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _lead(email, **overrides):
    payload = {
        "email": email, "first_name": "Taylor", "last_name": "Reed", "company": "Example Labs",
        "job_title": "VP of Engineering", "company_size": 250, "source": "test", "engagement_score": 8,
    }
    payload.update(overrides)
    return payload


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_create_and_get_lead():
    created = client.post("/api/v1/leads", json=_lead("create-get@example.org"))
    assert created.status_code == 201
    lead_id = created.json()["id"]
    fetched = client.get(f"/api/v1/leads/{lead_id}")
    assert fetched.status_code == 200
    assert fetched.json()["email"] == "create-get@example.org"


def test_duplicate_email_is_rejected_case_insensitively():
    client.post("/api/v1/leads", json=_lead("dupe@example.org"))
    response = client.post("/api/v1/leads", json=_lead("DUPE@example.org"))
    assert response.status_code == 409


def test_invalid_engagement_rejected():
    response = client.post("/api/v1/leads", json=_lead("bad-score@example.org", engagement_score=99))
    assert response.status_code == 422


def test_patch_recalculates_score():
    lead_id = client.post("/api/v1/leads", json=_lead("patch-score@example.org", engagement_score=0)).json()["id"]
    before = client.get(f"/api/v1/leads/{lead_id}").json()["lead_score"]
    after = client.patch(f"/api/v1/leads/{lead_id}", json={"engagement_score": 10}).json()["lead_score"]
    assert after > before


def test_patch_rejects_null_for_required_fields():
    lead_id = client.post("/api/v1/leads", json=_lead("null-check@example.org")).json()["id"]
    for field in ("company_size", "first_name", "engagement_score"):
        response = client.patch(f"/api/v1/leads/{lead_id}", json={field: None})
        assert response.status_code == 422, field
    # The lead is unchanged after the rejected requests.
    assert client.get(f"/api/v1/leads/{lead_id}").json()["first_name"] == "Taylor"


def test_enrich_missing_lead_returns_404():
    assert client.post("/api/v1/leads/999999/enrich").status_code == 404
