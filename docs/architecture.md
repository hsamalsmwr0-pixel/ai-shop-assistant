# Architecture

Facebook Page and Facebook Messenger events enter through Meta Webhooks. The API verifies the raw request body with X-Hub-Signature-256 before accepting events. The current webhook validates and parses events; tenant resolution and automatic send/receive processing are still pending.

Channel-specific payload parsing and sending stay inside the Facebook Messenger adapter. Product, order, and human-handoff rules belong in business services, not in webhook handlers.

## Tenant isolation

Every business-owned record is scoped by tenant_id. Customer-facing processing must resolve the tenant from the connected Page ID mapping; never trust a tenant identifier supplied by a customer message. The current management API uses tenant IDs for development and still requires staff authentication before public deployment.

## Store catalogue and answers

Products are stored per tenant with price, currency, stock state, description, and active state. The current assistant performs deterministic catalogue retrieval and answers only when it finds an exact product-name match in the tenant's active catalogue. It does not yet call a generative language model. Missing or ambiguous facts trigger human handoff rather than invented prices, availability, delivery times, or warranty decisions.

Delivery and warranty policy records must be added before automated answers for those topics are enabled.

## Conversations and messages

Conversations are unique per tenant, channel, and customer platform ID. Messages are stored with platform message IDs for deduplication. Assistant replies are idempotent for repeated inbound message IDs.

## Order lifecycle

An order is created as pending_confirmation with product name and price snapshots. It becomes confirmed only through the explicit confirmation endpoint. Pending or confirmed orders can be cancelled; invalid state transitions are rejected.

## Human handoff

A conversation can be moved to human_pending with an open handoff record. While human_pending, the assistant does not send automated replies. Staff can resolve the handoff and return the conversation to bot_active.

## Database

PostgreSQL is accessed asynchronously through SQLAlchemy. Alembic provides the initial schema migration. Run `alembic upgrade head` before starting a fresh database.

## Remaining production milestones

1. Add staff authentication, roles, and tenant authorization.
2. Map Meta Page IDs to tenants and process verified webhook events end-to-end.
3. Send assistant replies through the Messenger adapter with retry and rate-limit handling.
4. Add store-managed delivery and warranty policies.
5. Integrate an LLM behind grounded retrieval, output validation, and safe escalation.
6. Add staff inbox/dashboard, observability, backups, and production deployment.
