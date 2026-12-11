# Architecture

Facebook Page and Messenger events enter through Meta Webhooks. The API verifies the raw request body with X-Hub-Signature-256 before accepting events.

Channel-specific payload parsing and sending stay inside the Facebook Messenger adapter. Product, delivery, warranty, order, and human-handoff rules belong in business services, not in webhook handlers.

## Tenant isolation
Every business-owned record must be scoped by tenant_id. Never trust a tenant identifier supplied by a customer message.

## Grounded answers
Use shop-provided catalog and policy data only. If data is missing or ambiguous, ask a clarifying question or escalate to staff. Never invent prices, stock, delivery times, or warranty decisions.

## Order safety
Collect details, show a summary, and persist an order only after explicit customer confirmation. Add webhook event deduplication and idempotency before enabling live order creation.

## Next milestones
1. Parse Messenger webhook events and deduplicate message IDs.
2. Persist conversations and messages.
3. Build catalog, delivery, warranty, order and handoff services.
4. Add grounded AI orchestration.
5. Configure Meta test app, Page, permissions and webhook subscriptions.
6. Add staff dashboard, monitoring and production deployment.
