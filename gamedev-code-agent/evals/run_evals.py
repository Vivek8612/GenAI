"""Offline evaluation harness. Scores each task on outcome (files + content checks),
path (expected tools used, forbidden tools avoided) and cost (steps, tokens).
Usage:  python -m evals.run_evals            (live model; needs Azure OpenAI env vars)
Run it in CI on every prompt, tool or model change and compare against the last baseline."""
# json parses one task object per line from the evaluation file.
import json
# os builds repository, workspace, and trace paths.
import os
# shutil creates isolated copies and cleans them afterward.
import shutil
# tempfile provides a separate project directory for every evaluation task.
import tempfile

# AgentConfig defines workspace and trace settings.
from agent.config import AgentConfig
# CodeAgent executes the same ReAct loop that production uses.
from agent.core import CodeAgent

# ROOT identifies the project folder regardless of the current working directory.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def score(task, out, ws, tools_used):
    # Accumulate boolean outcome, path, and content checks in a named dictionary.
    checks = {}
    for f in task["expect_files"]:
        # Build the absolute path for each expected file.
        p = os.path.join(ws, f)
        # Record whether the file exists.
        checks[f"file:{f}"] = os.path.exists(p)
        # Read the file when it exists so content checks can be performed.
        text = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
        for s in task["must_contain"]:
            # Require every required substring in the expected file.
            checks[f"contains:{s}"] = s in text
    # Combine content from every file written during this run.
    written = "".join(open(os.path.join(ws, f), encoding="utf-8").read()
                      for f in out["files_written"] if os.path.exists(os.path.join(ws, f)))
    for s in task["must_not_contain"]:
        # Require forbidden substrings to be absent.
        checks[f"absent:{s}"] = s not in written
    for t in task.get("expect_tools", []):
        # Require each expected tool to appear in the callback trace.
        checks[f"used:{t}"] = t in tools_used
    for t in task.get("forbid_tools", []):
        # Require each forbidden tool to remain unused.
        checks[f"avoided:{t}"] = t not in tools_used
    # Return all booleans for aggregation.
    return checks


def main(llm=None):
    if llm is None:
        # Load the live provider only if no scripted/alternate model is supplied.
        from agent.llm import OpenAIChatLLM
        cfg0 = AgentConfig()
        llm = OpenAIChatLLM(cfg0.model, cfg0.provider, 0.0)
    # Store one summary row per evaluation task.
    rows = []
    with open(os.path.join(ROOT, "evals", "tasks.jsonl"), encoding="utf-8") as fh:
        # Parse non-empty lines as JSON task definitions.
        tasks = [json.loads(l) for l in fh if l.strip()]
    for task in tasks:
        # Create an isolated temporary directory and copy the sample project.
        tmp = tempfile.mkdtemp()
        ws = os.path.join(tmp, "proj")
        shutil.copytree(os.path.join(ROOT, "sample_project"), ws)
        # Configure this run for the isolated workspace and shared trace folder.
        cfg = AgentConfig(workspace_root=ws, trace_dir=os.path.join(ROOT, ".eval_traces"))
        # Record tool names in the order they are invoked.
        tools_used = []
        agent = CodeAgent(llm, cfg, approve=lambda k, d: True, on_event=lambda n, a: tools_used.append(n))
        # Run the task request through the production ReAct loop.
        out = agent.run(task["request"])
        # Score outputs and tool-path behavior.
        checks = score(task, out, ws, tools_used)
        # A task passes only when every named check succeeds.
        passed = all(checks.values())
        # Summarize pass status, checks, steps, and tokens for display.
        rows.append({"id": task["id"], "pass": passed, "checks_passed": sum(checks.values()),
                     "checks": len(checks), "steps": out["steps"], "tokens": out["tokens"]})
        # Remove the isolated project copy after its result is recorded.
        shutil.rmtree(tmp)
    # Print a compact table header.
    print(f"{'task':<12}{'pass':<6}{'checks':<10}{'steps':<7}tokens")
    for r in rows:
        # Print each task result and usage values.
        print(f"{r['id']:<12}{str(r['pass']):<6}{r['checks_passed']}/{r['checks']:<8}{r['steps']:<7}{r['tokens']}")
    # Calculate the fraction of tasks that passed every check.
    rate = sum(r["pass"] for r in rows) / len(rows)
    print(f"\nTask success rate: {rate:.0%}")
    # Return rows for programmatic callers and CI integrations.
    return rows


if __name__ == "__main__":
    # Execute the harness directly when run as a script.
    main()
