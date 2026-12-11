from dataclasses import dataclass

@dataclass(frozen=True)
class IncomingMessage:
    page_id: str
    sender_id: str
    message_id: str
    text: str

def extract_messages(payload: dict) -> list[IncomingMessage]:
    """Extract text messages from a Meta Page webhook payload."""
    messages: list[IncomingMessage] = []
    if payload.get("object") != "page":
        return messages
    for entry in payload.get("entry", []):
        page_id = str(entry.get("id", ""))
        for event in entry.get("messaging", []):
            message = event.get("message") or {}
            text = message.get("text")
            sender_id = (event.get("sender") or {}).get("id")
            message_id = message.get("mid")
            if text and sender_id and message_id and not message.get("is_echo", False):
                messages.append(IncomingMessage(
                    page_id=page_id,
                    sender_id=str(sender_id),
                    message_id=str(message_id),
                    text=str(text),
                ))
    return messages
