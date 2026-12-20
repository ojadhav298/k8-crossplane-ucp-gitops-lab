import hashlib
import json
import os
import time
from enum import Enum
from typing import Any

import httpx
import redis.asyncio as redis
from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

LEDGER_CORE_URL = os.getenv("LEDGER_CORE_URL", "http://ledger-core:8080")
REDIS_URL = os.getenv("REDIS_URL", "")
RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "120"))
IDEMPOTENCY_TTL_SEC = int(os.getenv("IDEMPOTENCY_TTL_SEC", "86400"))

REQUEST_COUNT = Counter(
    "edge_gateway_requests_total",
    "Total edge gateway requests",
    ["route", "method", "status", "channel"],
)
REQUEST_LATENCY = Histogram(
    "edge_gateway_request_duration_seconds",
    "Edge gateway request latency",
    ["route", "method", "channel"],
)

_mem_rate: dict[str, tuple[int, int]] = {}
_mem_idem: dict[str, dict[str, Any]] = {}
_redis_client: redis.Redis | None = None


class Channel(str, Enum):
    INTERNAL = "INTERNAL"
    UPI = "UPI"
    NEFT = "NEFT"
    SWIFT = "SWIFT"


class Leg(BaseModel):
    account_ref: str = Field(min_length=1, max_length=128)
    side: str = Field(pattern="^(DEBIT|CREDIT)$")
    amount_minor: int = Field(gt=0)


class CreateEntryRequest(BaseModel):
    currency: str = Field(pattern="^[A-Z]{3}$")
    channel: Channel
    legs: list[Leg] = Field(min_length=2)


app = FastAPI(title="meridian-edge-gateway", version="1.0.0")


@app.on_event("startup")
async def startup() -> None:
    global _redis_client
    if REDIS_URL:
        _redis_client = redis.from_url(REDIS_URL, decode_responses=True)


@app.on_event("shutdown")
async def shutdown() -> None:
    if _redis_client:
        await _redis_client.aclose()


def _payload_hash(payload: CreateEntryRequest) -> str:
    canonical = json.dumps(payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def _allow_rate_limit(key: str) -> tuple[bool, int]:
    window = int(time.time() // 60)
    retry_after = 60 - (int(time.time()) % 60)
    if _redis_client:
        bucket_key = f"rl:{key}:{window}"
        count = await _redis_client.incr(bucket_key)
        if count == 1:
            await _redis_client.expire(bucket_key, 65)
        return (count <= RATE_LIMIT_PER_MIN), retry_after

    prev_window, count = _mem_rate.get(key, (window, 0))
    count = count + 1 if prev_window == window else 1
    _mem_rate[key] = (window, count)
    return (count <= RATE_LIMIT_PER_MIN), retry_after


async def _idem_get(key: str) -> dict[str, Any] | None:
    if _redis_client:
        raw = await _redis_client.get(f"idem:{key}")
        return json.loads(raw) if raw else None
    item = _mem_idem.get(key)
    if item and item["expires_at"] > time.time():
        return item
    return None


async def _idem_set(key: str, value: dict[str, Any]) -> None:
    if _redis_client:
        await _redis_client.set(f"idem:{key}", json.dumps(value), ex=IDEMPOTENCY_TTL_SEC)
        return
    _mem_idem[key] = {**value, "expires_at": time.time() + IDEMPOTENCY_TTL_SEC}


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz() -> dict[str, str]:
    return {"status": "ready", "upstream": LEDGER_CORE_URL}


@app.get("/metrics")
async def metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/v1/entries", status_code=201)
async def create_entry(
    payload: CreateEntryRequest,
    request: Request,
    response: Response,
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=8, max_length=128),
    x_tenant_id: str = Header(default="default-tenant", alias="X-Tenant-Id"),
) -> Any:
    start = time.perf_counter()
    route = "/v1/entries"
    channel = payload.channel.value

    allowed, retry_after = await _allow_rate_limit(f"{x_tenant_id}:{channel}")
    if not allowed:
        REQUEST_COUNT.labels(route=route, method="POST", status="429", channel=channel).inc()
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(retry_after)},
        )

    debits = sum(leg.amount_minor for leg in payload.legs if leg.side == "DEBIT")
    credits = sum(leg.amount_minor for leg in payload.legs if leg.side == "CREDIT")
    if debits != credits:
        REQUEST_COUNT.labels(route=route, method="POST", status="422", channel=channel).inc()
        raise HTTPException(status_code=422, detail="Unbalanced double-entry legs")

    digest = _payload_hash(payload)
    idem_key = f"{x_tenant_id}:{idempotency_key}"
    existing = await _idem_get(idem_key)
    if existing:
        if existing["hash"] != digest:
            REQUEST_COUNT.labels(route=route, method="POST", status="409", channel=channel).inc()
            raise HTTPException(status_code=409, detail="Idempotency-Key reused with different payload")
        if existing["state"] == "IN_PROGRESS":
            REQUEST_COUNT.labels(route=route, method="POST", status="409", channel=channel).inc()
            raise HTTPException(status_code=409, detail="Request with Idempotency-Key is in flight", headers={"Retry-After": "2"})
        response.status_code = 200
        response.headers["Idempotency-Replayed"] = "true"
        REQUEST_COUNT.labels(route=route, method="POST", status="200", channel=channel).inc()
        return existing["body"]

    await _idem_set(idem_key, {"hash": digest, "state": "IN_PROGRESS"})

    headers = {
        "Idempotency-Key": idempotency_key,
        "X-Tenant-Id": x_tenant_id,
        "X-Request-Id": request.headers.get("x-request-id", ""),
        "traceparent": request.headers.get("traceparent", ""),
    }

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            upstream = await client.post(
                f"{LEDGER_CORE_URL}/v1/entries",
                json=payload.model_dump(mode="json"),
                headers=headers,
            )
    except httpx.HTTPError:
        await _idem_set(idem_key, {"hash": digest, "state": "FAILED"})
        REQUEST_COUNT.labels(route=route, method="POST", status="503", channel=channel).inc()
        raise HTTPException(status_code=503, detail="ledger-core unavailable (fail-closed)")

    if upstream.status_code >= 500:
        await _idem_set(idem_key, {"hash": digest, "state": "FAILED"})
        REQUEST_COUNT.labels(route=route, method="POST", status=str(upstream.status_code), channel=channel).inc()
        return JSONResponse(status_code=upstream.status_code, content={"status": "PENDING", "error": "upstream_error"})

    body = upstream.json() if upstream.content else {"status": "POSTED", "channel": channel}
    await _idem_set(idem_key, {"hash": digest, "state": "COMPLETED", "body": body})

    REQUEST_LATENCY.labels(route=route, method="POST", channel=channel).observe(time.perf_counter() - start)
    REQUEST_COUNT.labels(route=route, method="POST", status=str(upstream.status_code), channel=channel).inc()
    response.status_code = upstream.status_code
    return body
