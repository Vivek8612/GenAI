"""The mock refund service, Appendix A only. From the root of your repository:

    uv run uvicorn --app-dir <bundle>/programme/fixtures refund_service:app --port 8105

Appendix A asks participants to prove that a retried or resumed workflow does
not pay a customer twice. That proof needs a receiving service that honours an
idempotency key, because idempotency is a property of the receiving service,
not of the caller. A retry loop cannot make a non-idempotent endpoint safe.

    POST /refunds
        header  Idempotency-Key: <key>
        body    {"order_id": "8101-...", "amount_cents": 4500}

First call with a key executes and returns 201. Every later call with the
same key returns 200 and the stored result, and executes nothing. A different
body under a key already used is a conflict, 409, because that is a caller
bug and silently returning the old result would hide it.

Failure injection, so the retry path can actually be exercised:

    REFUND_FAIL=503     every call fails before it executes
    REFUND_TIMEOUT=8    every call sleeps this many seconds, then executes

REFUND_TIMEOUT is the interesting one. The refund still happens; only the
response is lost. A caller that retries without a key pays twice.
"""
from __future__ import annotations

import asyncio
import os
import uuid
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, Field

app = FastAPI(title="mock refund service")

# key -> stored result, plus the request it was created from
_SEEN: dict[str, dict] = {}
# every execution that actually moved money, so a test can count them
_EXECUTIONS: list[dict] = []


class RefundRequest(BaseModel):
    order_id: str
    amount_cents: int = Field(gt=0)


class RefundResult(BaseModel):
    refund_id: str
    order_id: str
    amount_cents: int
    status: str


@app.post("/refunds", response_model=RefundResult)
async def create_refund(
    body: RefundRequest,
    response: Response,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> RefundResult:
    if not idempotency_key:
        raise HTTPException(400, "Idempotency-Key header is required")

    seen = _SEEN.get(idempotency_key)
    if seen is not None:
        if seen["request"] != body.model_dump():
            raise HTTPException(409, "this idempotency key was used with a different body")
        response.status_code = 200
        return RefundResult(**seen["result"])

    if (fail := os.environ.get("REFUND_FAIL")):
        # Fails BEFORE executing, so a retry is safe and should succeed.
        raise HTTPException(int(fail), "refund provider unavailable")

    if (delay := os.environ.get("REFUND_TIMEOUT")):
        # Executes AFTER the caller has almost certainly given up. This is the
        # case that costs money when the retry carries no key.
        await asyncio.sleep(float(delay))

    result = RefundResult(
        refund_id=f"REF-{uuid.uuid4().hex[:8]}",
        order_id=body.order_id,
        amount_cents=body.amount_cents,
        status="executed",
    )
    _SEEN[idempotency_key] = {"request": body.model_dump(), "result": result.model_dump()}
    _EXECUTIONS.append(result.model_dump())
    response.status_code = 201
    return result


@app.get("/executions")
def executions() -> dict:
    """How many refunds actually moved money. The number your test asserts on."""
    return {"count": len(_EXECUTIONS), "executions": _EXECUTIONS}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
