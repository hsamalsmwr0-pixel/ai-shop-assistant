import httpx

from app.core.config import settings


class MessengerAPIError(RuntimeError):
    pass


class MessengerClient:
    def __init__(self, page_access_token: str | None = None) -> None:
        self.token = page_access_token or settings.meta_page_access_token
        self.base_url = f"https://graph.facebook.com/{settings.meta_graph_api_version}"

    async def send_text(self, recipient_id: str, text: str) -> dict:
        if not self.token:
            raise MessengerAPIError("META_PAGE_ACCESS_TOKEN is not configured")
        payload = {
            "recipient": {"id": recipient_id},
            "messaging_type": "RESPONSE",
            "message": {"text": text},
        }
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                response = await client.post(
                    f"{self.base_url}/me/messages",
                    params={"access_token": self.token},
                    json=payload,
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as exc:
            raise MessengerAPIError("Meta Send API request failed") from exc
        except ValueError as exc:
            raise MessengerAPIError("Meta Send API returned invalid JSON") from exc
