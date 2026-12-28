"""Customers REST service, deliberately separate so one can fail alone.
From the root of your repository: uv run uvicorn --app-dir <bundle>/programme/fixtures customers_service:app --port 8102"""
import os
from fastapi import FastAPI, HTTPException, Header
from data import CUSTOMERS

app = FastAPI(title="customers")
FAIL_MODE = os.getenv("CUSTOMERS_FAIL", "")

@app.get("/health")
def health(): return {"ok": True, "service": "customers", "fail_mode": FAIL_MODE}

@app.get("/customers/{customer_id}")
def get_customer(customer_id: str, x_tenant: str | None = Header(default=None)):
    if FAIL_MODE == "503":
        raise HTTPException(503, "customers service unavailable")
    c = CUSTOMERS.get(customer_id)
    if not c: raise HTTPException(404, "customer not found")
    if x_tenant and c["tenant"] != x_tenant:
        raise HTTPException(403, "customer belongs to another tenant")
    return c
