# gtm-intelligence-platform
Backend API for GTM intelligence and revenue automation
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

- REST endpoints for leads: create, list, retrieve, update.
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
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
pytest -q
```

For local tests, SQLite is used by default. Set `DATABASE_URL` to PostgreSQL for deployment.

## Example

```bash
curl -X POST http://localhost:8000/api/v1/leads \\
  -H 'Content-Type: application/json' \\
  -d '{"email":"alex@example.com","first_name":"Alex","last_name":"Morgan","company":"Northstar Labs","job_title":"VP of Sales","company_size":120,"source":"website","engagement_score":7}'
```

Enqueue enrichment using the returned lead `id`:

```bash
curl -X POST http://localhost:8000/api/v1/leads/1/enrich
```

## Environment variables

See `.env.example`. Never commit real API keys, passwords, or tokens.

## Engineering notes

- Scoring is deterministic and transparent; it is not represented as a trained ML model.
- The default CRM adapter is a local stub to keep the project runnable without external credentials.
- Background tasks are idempotent at the lead level for the provided enrichment operation.
- For production: add auth/RBAC, migrations, rate limits, audit trails, PII retention policies, observability exporters, and provider-specific webhook signature verification.
