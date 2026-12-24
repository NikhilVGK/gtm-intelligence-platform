# GTM Intelligence & Revenue Automation API

A portfolio backend project demonstrating lead ingestion, company/contact management, deterministic lead scoring, asynchronous enrichment, and CRM synchronization boundaries.

> This is a learning/portfolio implementation. It uses synthetic data and a pluggable CRM adapter. It does not claim to connect to a live HubSpot account unless credentials and a real adapter are configured.

## Architecture

```mermaid
flowchart LR
  Client[Client / CRM] --> API[FastAPI]
  API --> DB[(PostgreSQL)]
  API --> Redis[(Redis queue)]
  Redis --> Worker[Celery worker]
  Worker --> Enrich[Enrichment service]
  Enrich --> DB
  Worker --> Adapter[CRM adapter interface]
  Adapter --> CRM[External CRM - optional]
```

## Features

- REST endpoints for leads: create, list, retrieve, update (null values for required fields are rejected with 422).
- Signed CRM webhook receiver (`POST /api/v1/webhooks/crm`) with HMAC-SHA256 verification and idempotent event handling.
- HubSpot contact sync (upsert by email) with retries on 429 and 5xx responses, honouring `Retry-After`.
- Optional Claude account summary during enrichment, with automatic fallback to rule-based results.
- Email normalization and duplicate protection at the application layer.
- Explainable lead score based on role, company size, business email, and engagement signals.
- Background enrichment task using Celery and Redis.
- CRM adapter boundary with a safe local logging adapter; replace it with an authenticated provider adapter when ready.
- PostgreSQL persistence with SQLAlchemy.
- Request validation, structured error responses, health checks, and Pytest tests.
- Docker Compose for API, worker, PostgreSQL, and Redis.

## Run locally

```bash
cp .env.example .env
docker compose up --build
```

API docs: http://localhost:8000/docs  
Health: http://localhost:8000/health

Run tests locally:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\\activate
pip install -r requirements.txt
pytest -q
```

For local tests, SQLite is used by default. Set `DATABASE_URL` to PostgreSQL for deployment.

## Example

```bash
curl -X POST http://localhost:8000/api/v1/leads \
  -H 'Content-Type: application/json' \
  -d '{"email":"alex@example.com","first_name":"Alex","last_name":"Morgan","company":"Northstar Labs","job_title":"VP of Sales","company_size":120,"source":"website","engagement_score":7}'
```

Enqueue enrichment using the returned lead `id`:

```bash
curl -X POST http://localhost:8000/api/v1/leads/1/enrich
```

## Webhooks

Send events as JSON with an `X-Signature` header containing `sha256=` followed by the HMAC-SHA256 of the raw body, using `WEBHOOK_SECRET`:

```bash
BODY='{"event_id":"evt-1","lead":{"email":"alex@example.com","first_name":"Alex","last_name":"Morgan","company":"Northstar Labs","job_title":"VP of Sales","company_size":120,"source":"webhook","engagement_score":7}}'
SIG=$(printf '%s' "$BODY" | openssl dgst -sha256 -hmac "$WEBHOOK_SECRET" | awk '{print $2}')
curl -X POST http://localhost:8000/api/v1/webhooks/crm -H 'Content-Type: application/json' -H "X-Signature: sha256=$SIG" -d "$BODY"
```

Sending the same `event_id` again returns `{"status": "duplicate"}` and changes nothing. Idempotency keys are stored in Redis with a 24-hour TTL (or in memory when `IDEMPOTENCY_BACKEND=memory`). If processing fails, the key is released so the sender can retry.

## HubSpot and Claude (optional)

- Set `CRM_ADAPTER=hubspot` and `HUBSPOT_ACCESS_TOKEN` to sync contacts. This adapter has been unit-tested with mocked HubSpot responses only. Run it against a HubSpot test portal before relying on it.
- Set `ANTHROPIC_API_KEY` to add an AI-generated account summary during enrichment. Without it, enrichment is rule-based only. The Claude prompt is limited to the lead's own fields so it does not invent facts.

## Environment variables

See `.env.example`. Never commit real API keys, passwords, or tokens.

## Engineering notes

- Scoring is deterministic and transparent; it is not represented as a trained ML model.
- The default CRM adapter is a local stub to keep the project runnable without external credentials.
- Background tasks are idempotent at the lead level for the provided enrichment operation.
- For production: add auth/RBAC, database migrations (Alembic), API rate limits, audit trails, PII retention policies and observability exporters.
- Not included: AWS infrastructure (Terraform or similar). The Dockerfile and compose file run locally; deploying to AWS is a separate step.
