import pytest
import httpx
import hmac
import hashlib
import json
from datetime import datetime

WEBHOOK_URL = "http://localhost:8000/webhooks/events"
WEBHOOK_SECRET = "secret"

def generate_signature(payload: bytes) -> str:
    return hmac.new(WEBHOOK_SECRET.encode(), payload, hashlib.sha256).hexdigest()

@pytest.mark.anyio
async def test_send_webhook():
    payload = {
        "event": "user.created",
        "data": {"user_id": 12345, "email": "test@example.com"},
        "timestamp": datetime.now().isoformat()
    }

    payload_bytes = json.dumps(payload, separators=(',', ':'), sort_keys=True).encode()
    signature = generate_signature(payload_bytes)

    async with httpx.AsyncClient() as client:
        response = await client.post(
            WEBHOOK_URL,
            content=payload_bytes,
            headers={
                "X-Signature": signature,
                "Content-Type": "application/json"
            }
        )

    assert response.status_code == 200
    resp_json = response.json()
    assert resp_json["status"] == "success"
    assert "processed" in resp_json["message"]

@pytest.mark.anyio
async def test_send_webhook_invalid_signature():
    payload = {
        "event": "user.created",
        "data": {"user_id": 12345, "email": "test@example.com"},
        "timestamp": datetime.now().isoformat()
    }

    payload_bytes = json.dumps(payload, separators=(',', ':'), sort_keys=True).encode()

    invalid_signature = "invalidsignature123"

    async with httpx.AsyncClient() as client:
        response = await client.post(
            WEBHOOK_URL,
            content=payload_bytes,
            headers={
                "X-Signature": invalid_signature,
                "Content-Type": "application/json"
            }
        )

    assert response.status_code == 403
    resp_json = response.json()
    assert resp_json["detail"] == "Invalid signature"
