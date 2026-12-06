"""Interactive terminal front end.  Usage:
    python cli.py --workspace path/to/UnityProject
    python cli.py --workspace sample_project --demo      (offline demo, no API key needed)
"""
import argparse
import os

from agent.config import AgentConfig
from agent.core import CodeAgent


def ask_approval(kind, details):
    print("\n" + "=" * 70)
    if kind == "write_file":
        print(f"Agent wants to write {details['path']}\nReason: {details['reason']}\n")
        print(details["diff"][:6000] or "(new empty file)")
    else:
        print(f"Agent wants to run: {details['command']}")
    print("=" * 70)
    return input("Approve? [y/N] ").strip().lower() == "y"


def show_progress(tool, args):
    label = {"read_file": "Reading", "search_code": "Searching for", "write_file": "Writing",
             "run_command": "Running", "list_files": "Listing files", "get_template": "Loading template",
             "detect_engine": "Detecting engine"}.get(tool, tool)
    detail = args.get("path") or args.get("query") or args.get("command") or args.get("pattern") or ""
    print(f"  > {label} {detail}")


def demo_llm():
    from agent.llm import ScriptedLLM
    return ScriptedLLM([
        {"tool": "detect_engine"},
        {"tool": "search_code", "args": {"query": "class .*Bullet"}},
        {"tool": "get_template", "args": {"engine": "unity", "pattern": "object_pool"}},
        {"tool": "write_file", "args": {"path": "Assets/Scripts/BulletPool.cs",
                                        "content": __import__("agent.templates", fromlist=["x"]).TEMPLATES[("unity", "object_pool")].replace("ObjectPool", "BulletPool"),
                                        "reason": "Pool bullets to remove Instantiate/Destroy GC spikes."}},
        {"answer": "Created Assets/Scripts/BulletPool.cs. Add it to an empty GameObject, assign the Bullet prefab, "
                   "then call BulletPool.Get(pos, rot) instead of Instantiate and Release(go) instead of Destroy."},
    ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", default=".")
    ap.add_argument("--demo", action="store_true", help="Run offline with a scripted model")
    a = ap.parse_args()

    cfg = AgentConfig(workspace_root=os.path.abspath(a.workspace))
    if a.demo:
        llm = demo_llm()
    else:
        from agent.llm import OpenAIChatLLM
        llm = OpenAIChatLLM(cfg.model, cfg.provider, cfg.temperature)
    agent = CodeAgent(llm, cfg, approve=ask_approval, on_event=show_progress)

    print(f"GameDev Code Agent - workspace: {cfg.workspace_root}\nType a request, or 'exit'.")
    while True:
        req = "Add a bullet object pool" if a.demo else input("\nYou: ").strip()
        if req.lower() in {"exit", "quit"}:
            break
        if a.demo:
            print(f"\nYou: {req}")
        out = agent.run(req)
        print(f"\nAgent: {out['answer']}\n  [{out['steps']} steps, ~{out['tokens']} tokens, trace: {out['trace']}]")
        if a.demo:
            break


if __name__ == "__main__":
    main()
