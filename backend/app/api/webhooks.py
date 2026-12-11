import uuid

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.channels.facebook_messenger.client import MessengerAPIError, MessengerClient
from app.channels.facebook_messenger.events import extract_messages
from app.channels.facebook_messenger.signature import verify_meta_signature
from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models import Conversation, HumanHandoff, Message, Tenant
from app.services.catalog_assistant import answer_from_catalog

router = APIRouter(tags=["Meta Webhooks"])


@router.get("/webhooks/meta")
async def verify_webhook(
    mode: str | None = Query(default=None, alias="hub.mode"),
    verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> Response:
    if mode == "subscribe" and verify_token and verify_token == settings.meta_verify_token and challenge:
        return Response(content=challenge, media_type="text/plain")
    raise HTTPException(status_code=403, detail="Webhook verification failed")


async def process_incoming_message(
    db: AsyncSession,
    page_id: str,
    sender_id: str,
    message_id: str,
    text: str,
) -> str:
    """Persist, answer from the tenant catalogue, and send a Messenger reply."""
    if not settings.meta_page_id or page_id != settings.meta_page_id:
        return "ignored"

    if not settings.meta_tenant_id:
        raise HTTPException(status_code=503, detail="META_TENANT_ID is not configured")

    try:
        tenant_uuid = uuid.UUID(settings.meta_tenant_id)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail="META_TENANT_ID is invalid") from exc

    tenant = await db.get(Tenant, tenant_uuid)
    if tenant is None or tenant.status != "active":
        return "ignored"

    conversation = await db.scalar(
        select(Conversation).where(
            Conversation.tenant_id == tenant_uuid,
            Conversation.channel == "facebook_messenger",
            Conversation.customer_platform_id == sender_id,
        )
    )
    if conversation is None:
        conversation = Conversation(
            tenant_id=tenant_uuid,
            channel="facebook_messenger",
            customer_platform_id=sender_id,
        )
        db.add(conversation)
        await db.flush()

    duplicate = await db.scalar(
        select(Message).where(
            Message.conversation_id == conversation.id,
            Message.platform_message_id == message_id,
        )
    )
    if duplicate is not None:
        return "duplicate"

    db.add(
        Message(
            conversation_id=conversation.id,
            platform_message_id=message_id,
            direction="inbound",
            content=text,
        )
    )
    await db.flush()

    if conversation.status == "human_pending":
        await db.commit()
        return "human_pending"

    result = await answer_from_catalog(db, tenant_uuid, text)
    if result.requires_human:
        handoff = await db.scalar(
            select(HumanHandoff).where(HumanHandoff.conversation_id == conversation.id)
        )
        if handoff is None:
            db.add(
                HumanHandoff(
                    conversation_id=conversation.id,
                    reason="insufficient_catalog_data",
                    status="open",
                )
            )
        else:
            handoff.status = "open"
            handoff.reason = "insufficient_catalog_data"
        conversation.status = "human_pending"

    try:
        send_result = await MessengerClient().send_text(sender_id, result.text)
    except MessengerAPIError as exc:
        await db.rollback()
        raise HTTPException(status_code=502, detail="Could not deliver Messenger reply") from exc

    platform_reply_id = str(send_result.get("message_id") or f"assistant:{uuid.uuid4()}")
    db.add(
        Message(
            conversation_id=conversation.id,
            platform_message_id=platform_reply_id,
            direction="outbound",
            content=result.text,
        )
    )
    await db.commit()
    return "replied"


@router.post("/webhooks/meta")
async def receive_webhook(
    request: Request,
    x_hub_signature_256: str | None = Header(default=None, alias="X-Hub-Signature-256"),
) -> dict[str, int | str]:
    body = await request.body()
    if not verify_meta_signature(body, x_hub_signature_256, settings.meta_app_secret):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")
    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON payload") from exc

    messages = extract_messages(payload)
    if not messages:
        return {"status": "received", "messages_processed": 0}

    if not settings.meta_page_access_token:
        raise HTTPException(status_code=503, detail="META_PAGE_ACCESS_TOKEN is not configured")

    processed = 0
    async with AsyncSessionLocal() as db:
        for message in messages:
            outcome = await process_incoming_message(
                db=db,
                page_id=message.page_id,
                sender_id=message.sender_id,
                message_id=message.message_id,
                text=message.text,
            )
            if outcome == "replied":
                processed += 1

    return {"status": "processed", "messages_processed": processed}
