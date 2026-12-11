# AI Shop Assistant

A multi-store assistant backend for Facebook Pages and Facebook Messenger. The first release focuses on accurate product answers, conversation history, order confirmation, and escalation to a human employee.

## Current backend capabilities

- FastAPI application and health endpoint.
- Verified Meta webhook foundation (GET verification and POST signature validation).
- Tenant-scoped product catalogue with price, currency, availability, and archive support.
- Conversation and message persistence with duplicate-message protection.
- Orders with item-level price snapshots and explicit `pending_confirmation` then `confirmed` lifecycle.
- Human handoff records and conversation status management.
- A deterministic, catalogue-grounded assistant service. It only answers when a product name matches an active catalogue item; otherwise it requests human assistance rather than inventing store facts.
- PostgreSQL async persistence and an initial Alembic migration.
- GitHub Actions lint and test workflow.

## Local setup

From the repository root:

```bash
cp .env.example .env
docker compose up -d db
cd backend
python -m pip install -r ../requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

API documentation is available at `/docs`.

## Management API overview

All routes are under `/api/v1`.

| Capability | Route |
|---|---|
| Create/list products | `POST/GET /tenants/{tenant_id}/products` |
| Update/archive product | `PATCH/DELETE /tenants/{tenant_id}/products/{product_id}` |
| Create/list conversations | `POST/GET /tenants/{tenant_id}/conversations` |
| Store/list messages | `POST/GET /conversations/{conversation_id}/messages` |
| Create order awaiting confirmation | `POST /tenants/{tenant_id}/orders` |
| Confirm order | `POST /orders/{order_id}/confirm` |
| Open/resolve human handoff | `POST /conversations/{conversation_id}/handoff`, `POST /handoffs/{handoff_id}/resolve` |
| Run catalogue-grounded reply | `POST /conversations/{conversation_id}/assistant-reply` |

## Facebook Messenger webhook configuration

For the first live Messenger connection, configure these deployment environment variables:

- `META_VERIFY_TOKEN`: a random verification string entered in the Meta webhook settings.
- `META_APP_SECRET`: the Meta app secret used to validate webhook signatures.
- `META_PAGE_ID`: the Facebook Page ID subscribed to the webhook.
- `META_TENANT_ID`: the UUID of the active store record in the `tenants` table.
- `META_PAGE_ACCESS_TOKEN`: the Page access token used by the Messenger Send API.

The initial connector is configured for one Facebook Page per deployment. Do not commit real tokens or secrets. Multi-page connections require secure per-tenant token storage and management before production rollout.

## Important implementation boundaries

- The current assistant is a safe retrieval/rules MVP, not yet a connected generative language model. Product answers are grounded in the store catalogue; shipping, warranty, and policy knowledge still need dedicated store data before automated answers can be enabled for those topics.
- The management endpoints are development APIs and do not yet include staff authentication/authorization. Do not expose them publicly until authentication and tenant access controls are added.
- The Meta webhook currently verifies and parses events; full event-to-tenant mapping and automatic Messenger send/receive orchestration remain integration work.
- Configure real Meta credentials only through deployment environment secrets. Never commit access tokens or app secrets.
- Run `alembic upgrade head` before starting the API against a new database.

See [docs/architecture.md](docs/architecture.md) for the system design.
