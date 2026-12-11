from app.channels.facebook_messenger.events import extract_messages


def test_extract_text_message() -> None:
    payload = {
        "object": "page",
        "entry": [
            {
                "id": "page-1",
                "messaging": [
                    {
                        "sender": {"id": "customer-1"},
                        "message": {"mid": "message-1", "text": "كم السعر؟"},
                    }
                ],
            }
        ],
    }
    events = extract_messages(payload)
    assert len(events) == 1
    assert events[0].page_id == "page-1"
    assert events[0].sender_id == "customer-1"
    assert events[0].message_id == "message-1"
    assert events[0].text == "كم السعر؟"


def test_ignore_echo_and_non_page_events() -> None:
    assert extract_messages({"object": "instagram", "entry": []}) == []
    payload = {
        "object": "page",
        "entry": [
            {
                "id": "p",
                "messaging": [
                    {
                        "sender": {"id": "p"},
                        "message": {"mid": "m", "text": "echo", "is_echo": True},
                    }
                ],
            }
        ],
    }
    assert extract_messages(payload) == []


def test_ignore_non_text_and_incomplete_events() -> None:
    payload = {
        "object": "page",
        "entry": [
            {
                "id": "page-1",
                "messaging": [
                    {"sender": {"id": "customer-1"}, "message": {"mid": "sticker-1"}},
                    {"sender": {"id": "customer-2"}, "message": {"text": "missing id"}},
                    {"sender": {}, "message": {"mid": "message-3", "text": "missing sender"}},
                ],
            }
        ],
    }
    assert extract_messages(payload) == []
