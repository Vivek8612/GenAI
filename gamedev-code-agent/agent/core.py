"""The ReAct control loop with production guardrails: step/token budgets, repeat detection,
errors as observations, tracing, and a graceful fallback."""
# JSON is used to encode tool arguments and to serialize trace events.
import json
# OS helpers create the trace directory and build platform-safe file paths.
import os
# Time provides a Unix timestamp for each recorded event.
import time
# UUID creates a unique run identifier for trace files.
import uuid

# AgentConfig supplies default limits and workspace settings.
from .config import AgentConfig
# SYSTEM_PROMPT tells the model how to reason and which engine rules to follow.
from .prompts import SYSTEM_PROMPT
# ToolBox validates and executes all model-requested tools.
from .tools import ToolBox


class Tracer:
    """Writes one JSON line per event so every run can be replayed and evaluated."""

    def __init__(self, trace_dir: str):
        # Ensure the directory that receives trace files exists.
        os.makedirs(trace_dir, exist_ok=True)
        # Give this run a short unique identifier.
        self.run_id = uuid.uuid4().hex[:12]
        # Build the run's JSON Lines trace file path.
        self.path = os.path.join(trace_dir, f"{self.run_id}.jsonl")
        # Retain events in memory as well as writing them to disk.
        self.events = []

    def log(self, kind: str, **data):
        # Create an event containing timestamp, run ID, event kind, and custom fields.
        ev = {"t": round(time.time(), 3), "run": self.run_id, "kind": kind, **data}
        # Save the event to the in-memory list.
        self.events.append(ev)
        # Append the event as one JSON object per line.
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(ev, ensure_ascii=False, default=str) + "\n")


class CodeAgent:
    def __init__(self, llm, config: AgentConfig = None, approve=None, on_event=None):
        # Use the supplied configuration or create a default one.
        self.cfg = config or AgentConfig()
        # Store the language-model adapter that implements chat().
        self.llm = llm
        # Create the tool registry with approval and safety dependencies.
        self.tools = ToolBox(self.cfg, approve)
        # Use the supplied progress callback, or a no-op callback for silent hosts.
        self.on_event = on_event or (lambda kind, data: None)   # UI hook ("Reading PlayerMovement.cs...")
        # Start conversation history with the game-development system prompt.
        self.history = [{"role": "system", "content": SYSTEM_PROMPT}]

    def run(self, request: str) -> dict:
        # Create a new trace for this user request.
        tracer = Tracer(self.cfg.trace_dir)
        # Add the request to conversation history so later model calls have context.
        self.history.append({"role": "user", "content": request})
        # Record the original request in the trace.
        tracer.log("request", text=request)
        # Initialize cumulative token usage, repeated-call counts, and the final step count.
        tokens, seen, steps = 0, {}, 0
        # Track files changed by successful write_file calls.
        files_written = []

        # Run at most max_steps model/observation cycles.
        for steps in range(1, self.cfg.max_steps + 1):
            # ---- Reason ----
            # Ask the model for its next response using the history and available tool schemas.
            resp = self.llm.chat(self.history, self.tools.schemas())
            # Add this call's token usage to the run total.
            tokens += resp.tokens
            # Trace the model response and tool calls for debugging/evaluation.
            tracer.log("model", step=steps, content=resp.content, tool_calls=resp.tool_calls, tokens=resp.tokens)

            if not resp.tool_calls:                           # final answer
                # Add the model's final answer to history.
                self.history.append({"role": "assistant", "content": resp.content})
                # Record a successful completion and return the result payload.
                tracer.log("final", answer=resp.content, steps=steps, tokens=tokens)
                return {"answer": resp.content, "steps": steps, "tokens": tokens,
                        "files_written": files_written, "trace": tracer.path, "status": "ok"}

            # Convert model tool calls to the OpenAI-style assistant message format.
            self.history.append({"role": "assistant", "content": resp.content, "tool_calls": [
                {"id": c["id"], "type": "function",
                 "function": {"name": c["name"], "arguments": json.dumps(c["arguments"])}}
                for c in resp.tool_calls]})

            # ---- Act + Observe ----
            # Execute every tool call returned by the model in this turn.
            for call in resp.tool_calls:
                # Create a stable key from tool name and sorted arguments for repeat detection.
                key = call["name"] + json.dumps(call["arguments"], sort_keys=True)
                # Increment how many times this exact call has been attempted.
                seen[key] = seen.get(key, 0) + 1
                if "__invalid_json__" in call["arguments"]:
                    # Malformed model JSON cannot be executed; return a correction observation.
                    result = "ERROR: your tool arguments were not valid JSON. Send them again as a JSON object."
                elif seen[key] > self.cfg.max_repeat_calls:
                    # Stop the model from repeating the same call beyond the configured threshold.
                    result = ("LOOP GUARD: you already made this exact call. Use the earlier result, "
                              "try a different approach, or give your final answer.")
                else:
                    # Notify the UI/client that a tool is about to run.
                    self.on_event(call["name"], call["arguments"])
                    # Dispatch the tool call through the sandboxed toolbox.
                    result = self.tools.call(call["name"], call["arguments"])
                    if call["name"] == "write_file" and result.startswith("Wrote"):
                        # Record successfully written paths for the final result and budget fallback.
                        files_written.append(call["arguments"]["path"])
                # Trace tool arguments and a bounded portion of the result.
                tracer.log("tool", name=call["name"], args=call["arguments"], result=result[:2000])
                # Add the tool result to history so the model can observe it.
                self.history.append({"role": "tool", "tool_call_id": call["id"], "content": result})

            # ---- Budget check ----
            # Stop early if cumulative model usage exceeds the token budget.
            if tokens > self.cfg.max_tokens_budget:
                return self._fallback(tracer, "token budget reached", steps, tokens, files_written)

        # The loop exhausted the step limit; stop with a helpful fallback.
        return self._fallback(tracer, "step limit reached", steps, tokens, files_written)

    def _fallback(self, tracer, reason, steps, tokens, files_written):
        # Build a user-facing explanation showing why work stopped and what changed.
        msg = (f"I stopped before finishing ({reason}). Files changed so far: "
               f"{', '.join(files_written) or 'none'}. Try a smaller, more specific request.")
        # Trace the fallback reason and usage totals.
        tracer.log("fallback", reason=reason, steps=steps, tokens=tokens)
        # Return a stopped status instead of claiming the request was completed.
        return {"answer": msg, "steps": steps, "tokens": tokens, "files_written": files_written,
                "trace": tracer.path, "status": "stopped"}
