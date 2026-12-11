from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from app.channels.facebook_messenger.events import extract_messages
from app.channels.facebook_messenger.signature import verify_meta_signature
from app.core.config import settings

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
    # Next milestone: persist events, deduplicate message IDs, and enqueue processing.
    return {"status": "received", "text_messages_found": len(messages)}
