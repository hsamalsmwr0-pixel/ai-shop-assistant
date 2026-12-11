import hashlib
import hmac
from app.channels.facebook_messenger.signature import verify_meta_signature

def test_valid_signature() -> None:
    body = b'{"object":"page"}'
    secret = "test-secret"
    digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert verify_meta_signature(body, f"sha256={digest}", secret)

def test_invalid_signature_rejected() -> None:
    assert not verify_meta_signature(b"body", "sha256=wrong", "secret")

def test_missing_secret_rejected() -> None:
    assert not verify_meta_signature(b"body", "sha256=anything", "")
