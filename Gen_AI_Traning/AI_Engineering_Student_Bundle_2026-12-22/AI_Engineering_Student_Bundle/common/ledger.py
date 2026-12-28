"""Shared cost ledger. Every model call in the cohort project records here.

Week 7 asks for a price table in configuration and a cost per request. This is
that, hoisted to week 1 so the whole programme's spend is measurable.
"""
from __future__ import annotations
import json, os, pathlib, datetime, re

ROOT = pathlib.Path(__file__).resolve().parent
PRICES = json.loads((ROOT / "prices.json").read_text())
LEDGER = ROOT.parent / "logs" / "spend.jsonl"
LEDGER.parent.mkdir(parents=True, exist_ok=True)

def cost(model: str, tokens_in: int = 0, tokens_out: int = 0) -> float:
    p = PRICES.get(model)
    if not isinstance(p, dict):
        # Providers report dated snapshots, e.g. gpt-4.1-mini-2025-04-14. Price them as the base model.
        p = PRICES.get(re.sub(r"-\d{4}-\d{2}-\d{2}$", "", model))
    if not isinstance(p, dict):
        # An unpriced name used to cost $0 silently, which hides real spend.
        priced = ", ".join(k for k, v in PRICES.items() if isinstance(v, dict))
        raise ValueError(f"no price for model {model!r} in {ROOT / 'prices.json'}. "
                         f"Priced models: {priced}. Record under one of those names, "
                         f"or add this model to prices.json.")
    return (tokens_in or 0) / 1e6 * p["input"] + (tokens_out or 0) / 1e6 * p["output"]

def record(week: str, step: str, model: str, tokens_in: int = 0, tokens_out: int = 0,
           calls: int = 1, note: str = "") -> float:
    c = cost(model, tokens_in, tokens_out)
    row = {"ts": datetime.datetime.now().isoformat(timespec="seconds"),
           "week": week, "step": step, "model": model, "calls": calls,
           "tokens_in": tokens_in, "tokens_out": tokens_out,
           "cost_usd": round(c, 6), "note": note}
    with LEDGER.open("a") as f:
        f.write(json.dumps(row) + "\n")
    return c

def summary() -> dict:
    if not LEDGER.exists():
        return {}
    weeks: dict[str, dict] = {}
    for line in LEDGER.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        w = weeks.setdefault(r["week"], {"calls": 0, "in": 0, "out": 0, "usd": 0.0})
        w["calls"] += r["calls"]; w["in"] += r["tokens_in"]
        w["out"] += r["tokens_out"]; w["usd"] += r["cost_usd"]
    return weeks

if __name__ == "__main__":
    s = summary()
    print(f"{'week':<12}{'calls':>7}{'tok in':>10}{'tok out':>10}{'USD':>12}")
    tot = 0.0
    for w in sorted(s):
        d = s[w]; tot += d["usd"]
        print(f"{w:<12}{d['calls']:>7}{d['in']:>10}{d['out']:>10}{d['usd']:>12.5f}")
    print(f"{'TOTAL':<12}{'':>7}{'':>10}{'':>10}{tot:>12.5f}")
