"""The ReAct control loop with production guardrails: step/token budgets, repeat detection,
errors as observations, tracing, and a graceful fallback."""
import json
import os
import time
import uuid

from .config import AgentConfig
from .prompts import SYSTEM_PROMPT
from .tools import ToolBox


class Tracer:
    """Writes one JSON line per event so every run can be replayed and evaluated."""

    def __init__(self, trace_dir: str):
        os.makedirs(trace_dir, exist_ok=True)
        self.run_id = uuid.uuid4().hex[:12]
        self.path = os.path.join(trace_dir, f"{self.run_id}.jsonl")
        self.events = []

    def log(self, kind: str, **data):
        ev = {"t": round(time.time(), 3), "run": self.run_id, "kind": kind, **data}
        self.events.append(ev)
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(ev, ensure_ascii=False, default=str) + "\n")


class CodeAgent:
    def __init__(self, llm, config: AgentConfig = None, approve=None, on_event=None):
        self.cfg = config or AgentConfig()
        self.llm = llm
        self.tools = ToolBox(self.cfg, approve)
        self.on_event = on_event or (lambda kind, data: None)   # UI hook ("Reading PlayerMovement.cs...")
        self.history = [{"role": "system", "content": SYSTEM_PROMPT}]

    def run(self, request: str) -> dict:
        tracer = Tracer(self.cfg.trace_dir)
        self.history.append({"role": "user", "content": request})
        tracer.log("request", text=request)
        tokens, seen, steps = 0, {}, 0
        files_written = []

        for steps in range(1, self.cfg.max_steps + 1):
            # ---- Reason ----
            resp = self.llm.chat(self.history, self.tools.schemas())
            tokens += resp.tokens
            tracer.log("model", step=steps, content=resp.content, tool_calls=resp.tool_calls, tokens=resp.tokens)

            if not resp.tool_calls:                           # final answer
                self.history.append({"role": "assistant", "content": resp.content})
                tracer.log("final", answer=resp.content, steps=steps, tokens=tokens)
                return {"answer": resp.content, "steps": steps, "tokens": tokens,
                        "files_written": files_written, "trace": tracer.path, "status": "ok"}

            self.history.append({"role": "assistant", "content": resp.content, "tool_calls": [
                {"id": c["id"], "type": "function",
                 "function": {"name": c["name"], "arguments": json.dumps(c["arguments"])}}
                for c in resp.tool_calls]})

            # ---- Act + Observe ----
            for call in resp.tool_calls:
                key = call["name"] + json.dumps(call["arguments"], sort_keys=True)
                seen[key] = seen.get(key, 0) + 1
                if "__invalid_json__" in call["arguments"]:
                    result = "ERROR: your tool arguments were not valid JSON. Send them again as a JSON object."
                elif seen[key] > self.cfg.max_repeat_calls:
                    result = ("LOOP GUARD: you already made this exact call. Use the earlier result, "
                              "try a different approach, or give your final answer.")
                else:
                    self.on_event(call["name"], call["arguments"])
                    result = self.tools.call(call["name"], call["arguments"])
                    if call["name"] == "write_file" and result.startswith("Wrote"):
                        files_written.append(call["arguments"]["path"])
                tracer.log("tool", name=call["name"], args=call["arguments"], result=result[:2000])
                self.history.append({"role": "tool", "tool_call_id": call["id"], "content": result})

            # ---- Budget check ----
            if tokens > self.cfg.max_tokens_budget:
                return self._fallback(tracer, "token budget reached", steps, tokens, files_written)

        return self._fallback(tracer, "step limit reached", steps, tokens, files_written)

    def _fallback(self, tracer, reason, steps, tokens, files_written):
        msg = (f"I stopped before finishing ({reason}). Files changed so far: "
               f"{', '.join(files_written) or 'none'}. Try a smaller, more specific request.")
        tracer.log("fallback", reason=reason, steps=steps, tokens=tokens)
        return {"answer": msg, "steps": steps, "tokens": tokens, "files_written": files_written,
                "trace": tracer.path, "status": "stopped"}
