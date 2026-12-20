from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

VALID_PAYLOAD = {
    "currency": "INR",
    "channel": "UPI",
    "legs": [
        {"account_ref": "a1", "side": "DEBIT", "amount_minor": 100},
        {"account_ref": "a2", "side": "CREDIT", "amount_minor": 100},
    ],
}


def test_unbalanced_legs_422():
    bad = {
        "currency": "INR",
        "channel": "UPI",
        "legs": [
            {"account_ref": "a1", "side": "DEBIT", "amount_minor": 100},
            {"account_ref": "a2", "side": "CREDIT", "amount_minor": 90},
        ],
    }
    res = client.post("/v1/entries", json=bad, headers={"Idempotency-Key": "idem-422-1"})
    assert res.status_code == 422


def test_upstream_down_fail_closed_503():
    with patch("app.main.httpx.AsyncClient") as mock_client:
        instance = mock_client.return_value.__aenter__.return_value
        instance.post = AsyncMock(side_effect=httpx.ConnectError("connection refused"))
        res = client.post("/v1/entries", json=VALID_PAYLOAD, headers={"Idempotency-Key": "idem-503-1"})
        assert res.status_code == 503


def test_idempotency_conflict_409_and_replay_200():
    ok_resp = AsyncMock()
    ok_resp.status_code = 201
    ok_resp.content = b'{"status":"POSTED","channel":"UPI"}'
    ok_resp.json = lambda: {"status": "POSTED", "channel": "UPI"}

    with patch("app.main.httpx.AsyncClient") as mock_client:
        instance = mock_client.return_value.__aenter__.return_value
        instance.post = AsyncMock(return_value=ok_resp)

        r1 = client.post("/v1/entries", json=VALID_PAYLOAD, headers={"Idempotency-Key": "idem-dup-1"})
        assert r1.status_code == 201

        r2 = client.post("/v1/entries", json=VALID_PAYLOAD, headers={"Idempotency-Key": "idem-dup-1"})
        assert r2.status_code == 200
        assert r2.headers.get("Idempotency-Replayed") == "true"

    mutated = {
        "currency": "INR",
        "channel": "UPI",
        "legs": [
            {"account_ref": "a1", "side": "DEBIT", "amount_minor": 200},
            {"account_ref": "a2", "side": "CREDIT", "amount_minor": 200},
        ],
    }
    r3 = client.post("/v1/entries", json=mutated, headers={"Idempotency-Key": "idem-dup-1"})
    assert r3.status_code == 409


def test_rate_limit_429_and_retry_after():
    with patch("app.main._allow_rate_limit", new=AsyncMock(return_value=(False, 37))):
        res = client.post("/v1/entries", json=VALID_PAYLOAD, headers={"Idempotency-Key": "idem-429-1"})
        assert res.status_code == 429
        assert res.headers.get("Retry-After") == "37"
