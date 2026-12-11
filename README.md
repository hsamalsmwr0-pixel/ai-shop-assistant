# AI Shop Assistant

Multi-tenant customer-service assistant for **Facebook Pages and Facebook Messenger**.

## First-release scope
- Product and price enquiries grounded in shop-managed catalog data.
- Delivery, warranty, and after-sales information.
- Order-detail collection with explicit customer confirmation.
- Human escalation when requested or when information is uncertain.

## Architecture
Facebook Page / Messenger -> Meta Webhooks -> FastAPI -> Messenger adapter -> business services -> PostgreSQL.

## Run locally
Requires Python 3.11+ and Docker Compose.

```bash
cp .env.example .env
docker compose up -d db
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --app-dir backend --reload
```

Open http://127.0.0.1:8000/docs and check /api/v1/health.

## Meta webhook
Callback URL: https://YOUR_PUBLIC_HOST/api/v1/webhooks/meta
Set the same META_VERIFY_TOKEN in Meta Developer settings and .env.
POST requests require X-Hub-Signature-256 validation using META_APP_SECRET.
Never commit access tokens or app secrets.

## Current status
Backend foundation, health endpoint, webhook verification, signature validation, Messenger Send API client, initial models, and tests. AI orchestration, complete order workflow, migrations, dashboard, and production human-handoff workflow are subsequent milestones.
