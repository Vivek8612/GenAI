"""The booking service, replacing the calendar sandbox.
From the root of your repository: uv run uvicorn --app-dir <bundle>/programme/fixtures booking_service:app --port 8103

Deliberately supports forcing a clash and forcing a failure, because the
capstone demo has to show both on demand.
"""
import os, datetime as dt
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="booking")
FAIL = os.getenv("BOOKING_FAIL", "")
_SLOTS: dict[str, dict] = {}
WORKING = range(9, 17)          # 09:00 to 16:59 local, weekdays only

class BookReq(BaseModel):
    customer_id: str
    tenant: str
    starts_at: str              # ISO 8601
    reason: str = "callback"

@app.get("/health")
def health(): return {"ok": True, "service": "booking", "fail_mode": FAIL, "booked": len(_SLOTS)}

@app.get("/availability")
def availability(date: str, tenant: str):
    if FAIL == "503": raise HTTPException(503, "booking service unavailable")
    d = dt.date.fromisoformat(date)
    taken = {s["starts_at"] for s in _SLOTS.values() if s["tenant"] == tenant}
    free = []
    for h in WORKING:
        iso = dt.datetime.combine(d, dt.time(h)).isoformat()
        if iso not in taken and d.weekday() < 5:
            free.append(iso)
    return {"date": date, "weekday": d.weekday() < 5, "free": free}

@app.post("/bookings")
def book(req: BookReq):
    if FAIL == "503": raise HTTPException(503, "booking service unavailable")
    start = dt.datetime.fromisoformat(req.starts_at)
    if start.weekday() >= 5 or start.hour not in WORKING:
        raise HTTPException(422, "outside working hours")
    for s in _SLOTS.values():
        if s["tenant"] == req.tenant and s["starts_at"] == req.starts_at:
            raise HTTPException(409, "slot already taken")
    bid = f"B-{len(_SLOTS)+1:04d}"
    _SLOTS[bid] = {"booking_id": bid, **req.model_dump()}
    return _SLOTS[bid]

@app.delete("/bookings/{booking_id}")
def cancel(booking_id: str):
    if booking_id not in _SLOTS: raise HTTPException(404, "no such booking")
    return {"cancelled": _SLOTS.pop(booking_id)["booking_id"]}
