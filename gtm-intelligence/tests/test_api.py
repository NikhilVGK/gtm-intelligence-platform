from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health():
    assert client.get("/health").json() == {"status": "ok"}

def test_create_and_get_lead():
    payload = {
        "email": "portfolio-test-gtm@example.org",
        "first_name": "Taylor", "last_name": "Reed", "company": "Example Labs",
        "job_title": "VP of Engineering", "company_size": 250,
        "source": "test", "engagement_score": 8
    }
    created = client.post("/api/v1/leads", json=payload)
    assert created.status_code in (201, 409)
    if created.status_code == 409:
        return
    lead_id = created.json()["id"]
    fetched = client.get(f"/api/v1/leads/{lead_id}")
    assert fetched.status_code == 200
    assert fetched.json()["email"] == payload["email"]

def test_invalid_engagement_rejected():
    response = client.post("/api/v1/leads", json={
        "email": "bad-score@example.org", "first_name": "A", "last_name": "B",
        "company": "C", "engagement_score": 99
    })
    assert response.status_code == 422
