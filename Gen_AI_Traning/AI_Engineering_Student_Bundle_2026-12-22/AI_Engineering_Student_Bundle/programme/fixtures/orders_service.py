"""Orders REST service. From the root of your repository:
uv run uvicorn --app-dir <bundle>/programme/fixtures orders_service:app --port 8101

ORDERS_FAIL=503      every orders call fails with 503
ORDERS_FAIL=flaky    half of them do
ORDERS_FAIL=timeout  every orders call waits ORDERS_TIMEOUT_SECONDS (default 10),
                     then answers normally, so a client with a shorter timeout gives up
/health never fails.
"""
import os, random, time
from fastapi import FastAPI, HTTPException, Header
from data import ORDERS

app = FastAPI(title="orders")
FAIL_MODE = os.getenv("ORDERS_FAIL", "")     # "" | "503" | "flaky" | "timeout"
TIMEOUT_S = float(os.getenv("ORDERS_TIMEOUT_SECONDS", "10"))

def _maybe_fail():
    if FAIL_MODE == "503":
        raise HTTPException(503, "orders service unavailable")
    if FAIL_MODE == "flaky" and random.random() < 0.5:
        raise HTTPException(503, "orders service unavailable")
    if FAIL_MODE == "timeout":
        time.sleep(TIMEOUT_S)    # sync handlers run in a worker thread: this blocks one request, not the server

@app.get("/health")
def health(): return {"ok": True, "service": "orders", "fail_mode": FAIL_MODE}

@app.get("/orders/{order_id}")
def get_order(order_id: str, x_tenant: str | None = Header(default=None)):
    _maybe_fail()
    o = ORDERS.get(order_id)
    if not o: raise HTTPException(404, "order not found")
    if x_tenant and o["tenant"] != x_tenant:
        raise HTTPException(403, "order belongs to another tenant")
    return o

@app.get("/customers/{customer_id}/orders")
def orders_for(customer_id: str, x_tenant: str | None = Header(default=None)):
    _maybe_fail()
    return [o for o in ORDERS.values()
            if o["customer_id"] == customer_id and (not x_tenant or o["tenant"] == x_tenant)]
