"""Offline evaluation harness. Scores each task on outcome (files + content checks),
path (expected tools used, forbidden tools avoided) and cost (steps, tokens).
Usage:  python -m evals.run_evals            (live model; needs Azure OpenAI env vars)
Run it in CI on every prompt, tool or model change and compare against the last baseline."""
import json
import os
import shutil
import tempfile

from agent.config import AgentConfig
from agent.core import CodeAgent

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def score(task, out, ws, tools_used):
    checks = {}
    for f in task["expect_files"]:
        p = os.path.join(ws, f)
        checks[f"file:{f}"] = os.path.exists(p)
        text = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
        for s in task["must_contain"]:
            checks[f"contains:{s}"] = s in text
    written = "".join(open(os.path.join(ws, f), encoding="utf-8").read()
                      for f in out["files_written"] if os.path.exists(os.path.join(ws, f)))
    for s in task["must_not_contain"]:
        checks[f"absent:{s}"] = s not in written
    for t in task.get("expect_tools", []):
        checks[f"used:{t}"] = t in tools_used
    for t in task.get("forbid_tools", []):
        checks[f"avoided:{t}"] = t not in tools_used
    return checks


def main(llm=None):
    if llm is None:
        from agent.llm import OpenAIChatLLM
        cfg0 = AgentConfig()
        llm = OpenAIChatLLM(cfg0.model, cfg0.provider, 0.0)
    rows = []
    with open(os.path.join(ROOT, "evals", "tasks.jsonl"), encoding="utf-8") as fh:
        tasks = [json.loads(l) for l in fh if l.strip()]
    for task in tasks:
        tmp = tempfile.mkdtemp()
        ws = os.path.join(tmp, "proj")
        shutil.copytree(os.path.join(ROOT, "sample_project"), ws)
        cfg = AgentConfig(workspace_root=ws, trace_dir=os.path.join(ROOT, ".eval_traces"))
        tools_used = []
        agent = CodeAgent(llm, cfg, approve=lambda k, d: True, on_event=lambda n, a: tools_used.append(n))
        out = agent.run(task["request"])
        checks = score(task, out, ws, tools_used)
        passed = all(checks.values())
        rows.append({"id": task["id"], "pass": passed, "checks_passed": sum(checks.values()),
                     "checks": len(checks), "steps": out["steps"], "tokens": out["tokens"]})
        shutil.rmtree(tmp)
    print(f"{'task':<12}{'pass':<6}{'checks':<10}{'steps':<7}tokens")
    for r in rows:
        print(f"{r['id']:<12}{str(r['pass']):<6}{r['checks_passed']}/{r['checks']:<8}{r['steps']:<7}{r['tokens']}")
    rate = sum(r["pass"] for r in rows) / len(rows)
    print(f"\nTask success rate: {rate:.0%}")
    return rows


if __name__ == "__main__":
    main()
