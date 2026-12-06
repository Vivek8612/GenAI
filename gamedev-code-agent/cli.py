"""Interactive terminal front end. Usage:
    python cli.py --workspace path/to/UnityProject
    python cli.py --workspace sample_project --demo      (offline demo, no API key needed)
"""
# argparse parses command-line options.
import argparse
# os converts the selected workspace to an absolute path.
import os

# AgentConfig is the shared runtime configuration.
from agent.config import AgentConfig
# CodeAgent owns the ReAct loop and tool orchestration.
from agent.core import CodeAgent


def ask_approval(kind, details):
    # Draw a separator and heading around each approval request.
    print("\n" + "=" * 70)
    if kind == "write_file":
        # Show the write target, reason, and proposed unified diff.
        print(f"Agent wants to write {details['path']}\nReason: {details['reason']}\n")
        print(details["diff"][:6000] or "(new empty file)")
    else:
        # Show the command for approval if the action is command execution.
        print(f"Agent wants to run: {details['command']}")
    # Ask for explicit confirmation; only lowercase 'y' approves.
    print("=" * 70)
    return input("Approve? [y/N] ").strip().lower() == "y"


def show_progress(tool, args):
    # Map internal tool names to short user-friendly action labels.
    label = {"read_file": "Reading", "search_code": "Searching for", "write_file": "Writing",
             "run_command": "Running", "list_files": "Listing files", "get_template": "Loading template",
             "detect_engine": "Detecting engine"}.get(tool, tool)
    # Extract the most relevant argument for display.
    detail = args.get("path") or args.get("query") or args.get("command") or args.get("pattern") or ""
    # Print a concise progress line.
    print(f"  > {label} {detail}")


def demo_llm():
    # Load the fake model implementation only when demo mode is requested.
    from agent.llm import ScriptedLLM
    # Replay a deterministic sequence that detects Unity, searches bullets, loads a pool template,
    # writes a sample pool file, and returns a final explanation.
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
    # Define command-line options for workspace and demo mode.
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", default=".")
    ap.add_argument("--demo", action="store_true", help="Run offline with a scripted model")
    # Parse the supplied arguments.
    a = ap.parse_args()

    # Resolve the workspace once and share it with the agent configuration.
    cfg = AgentConfig(workspace_root=os.path.abspath(a.workspace))
    if a.demo:
        # Use the offline scripted model for demos and tests.
        llm = demo_llm()
    else:
        # Load the live provider adapter only when demo mode is off.
        from agent.llm import OpenAIChatLLM
        llm = OpenAIChatLLM(cfg.model, cfg.provider, cfg.temperature)
    # Create the agent with approval and progress callbacks.
    agent = CodeAgent(llm, cfg, approve=ask_approval, on_event=show_progress)

    # Announce the selected workspace and interaction commands.
    print(f"GameDev Code Agent - workspace: {cfg.workspace_root}\nType a request, or 'exit'.")
    while True:
        # Use a fixed demo request or prompt the interactive user.
        req = "Add a bullet object pool" if a.demo else input("\nYou: ").strip()
        if req.lower() in {"exit", "quit"}:
            # Exit cleanly on either supported quit command.
            break
        if a.demo:
            # Echo the fixed demo request to make terminal output clear.
            print(f"\nYou: {req}")
        # Execute one complete ReAct run.
        out = agent.run(req)
        # Display the answer, usage, and trace location.
        print(f"\nAgent: {out['answer']}\n  [{out['steps']} steps, ~{out['tokens']} tokens, trace: {out['trace']}]")
        if a.demo:
            # Stop after one scripted request because interactive prompts are unnecessary.
            break

if __name__ == "__main__":
    # Start the CLI only when this module is executed directly.
    main()
