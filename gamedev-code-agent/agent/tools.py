"""Tool registry. Each tool: narrow job, typed JSON-schema inputs, clear errors, sandboxed access."""
import difflib
import fnmatch
import json
import os
import re
import subprocess

from .config import AgentConfig
from .safety import (SafetyError, check_command, find_secrets,
                     resolve_in_workspace, wrap_untrusted)
from .templates import get_template, list_templates

CODE_EXT = (".cs", ".cpp", ".h", ".hpp", ".gd", ".py", ".shader", ".hlsl", ".json", ".md")


class ToolBox:
    """Holds the tools plus the context they need (config, approval callback)."""

    def __init__(self, config: AgentConfig, approve=None):
        self.cfg = config
        # approve(kind, details) -> bool. Default: deny, so writes never happen silently.
        self.approve = approve or (lambda kind, details: False)
        self._registry = {
            "detect_engine": (self.detect_engine, "Detect which game engine the project uses (Unity, Unreal, Godot).", {}),
            "list_files": (self.list_files, "List code files in the project. Optionally filter with a glob such as '*.cs'.",
                           {"pattern": {"type": "string", "description": "Glob filter, e.g. '*.cs'. Default all code files."}}),
            "read_file": (self.read_file, "Read a project file with line numbers. Use before editing a file.",
                          {"path": {"type": "string", "description": "Path relative to the project root."}}),
            "search_code": (self.search_code, "Search the project for a regex (class names, methods, usages). Returns file:line matches.",
                            {"query": {"type": "string", "description": "Regular expression to search for."}}),
            "get_template": (self.get_template, "Get a studio-approved code template to adapt. Call with no pattern to list them.",
                             {"engine": {"type": "string", "description": "unity | unreal | godot"},
                              "pattern": {"type": "string", "description": "e.g. object_pool, state_machine, singleton"}}),
            "write_file": (self.write_file, "Create or overwrite a file with complete new content. A human must approve the diff.",
                           {"path": {"type": "string", "description": "Path relative to the project root."},
                            "content": {"type": "string", "description": "The full file content."},
                            "reason": {"type": "string", "description": "One sentence on why this change is needed."}}),
            "run_command": (self.run_command, "Run an allow-listed build/test command and return its output (e.g. 'dotnet build').",
                            {"command": {"type": "string", "description": "The command line to run."}}),
        }
        self._required = {"read_file": ["path"], "search_code": ["query"], "write_file": ["path", "content", "reason"],
                          "run_command": ["command"], "get_template": ["engine"]}

    # ---------- schema for the model ----------
    def schemas(self) -> list:
        out = []
        for name, (_, desc, props) in self._registry.items():
            out.append({"type": "function", "function": {
                "name": name, "description": desc,
                "parameters": {"type": "object", "properties": props,
                               "required": self._required.get(name, []), "additionalProperties": False}}})
        return out

    def call(self, name: str, args: dict) -> str:
        """Run a tool. Every failure comes back as text the model can act on, never as a crash."""
        if name not in self._registry:
            return f"ERROR: unknown tool '{name}'. Available: {', '.join(self._registry)}"
        missing = [r for r in self._required.get(name, []) if r not in args]
        if missing:
            return f"ERROR: missing required argument(s): {', '.join(missing)}"
        try:
            return self._registry[name][0](**args)
        except SafetyError as e:
            return f"BLOCKED: {e}"
        except TypeError as e:
            return f"ERROR: bad arguments for {name}: {e}"
        except Exception as e:  # noqa: BLE001
            return f"ERROR: {type(e).__name__}: {e}"

    # ---------- tools ----------
    def detect_engine(self) -> str:
        root = self.cfg.workspace_root
        entries = set(os.listdir(root))
        if "ProjectSettings" in entries and os.path.isdir(os.path.join(root, "Assets")):
            return "unity (C#). Scripts usually live under Assets/Scripts."
        if any(e.endswith(".uproject") for e in entries):
            return "unreal (C++). Source lives under Source/<Module>."
        if "project.godot" in entries:
            return "godot (GDScript)."
        return "unknown engine. Ask the developer which engine they use."

    def _walk(self):
        skip = {".git", "Library", "Temp", "Obj", "obj", "Intermediate", "Binaries", ".godot", "node_modules"}
        for d, dirs, files in os.walk(self.cfg.workspace_root):
            dirs[:] = [x for x in dirs if x not in skip]
            for f in files:
                if f.endswith(CODE_EXT):
                    yield os.path.relpath(os.path.join(d, f), self.cfg.workspace_root).replace("\\", "/")

    def list_files(self, pattern: str = "*") -> str:
        files = [f for f in self._walk() if fnmatch.fnmatch(os.path.basename(f), pattern)]
        if not files:
            return f"No files match '{pattern}'."
        return "\n".join(sorted(files)[:200]) + ("\n...(truncated)" if len(files) > 200 else "")

    def read_file(self, path: str) -> str:
        full = resolve_in_workspace(self.cfg.workspace_root, path)
        if not os.path.isfile(full):
            return f"ERROR: file '{path}' not found. Use list_files to see what exists."
        if os.path.getsize(full) > self.cfg.max_file_bytes:
            return f"ERROR: '{path}' is too large to read whole. Use search_code to find the relevant part."
        with open(full, encoding="utf-8", errors="replace") as fh:
            numbered = "".join(f"{i + 1:4}| {line}" for i, line in enumerate(fh))
        return wrap_untrusted(numbered)

    def search_code(self, query: str) -> str:
        try:
            rx = re.compile(query)
        except re.error as e:
            return f"ERROR: invalid regex: {e}"
        hits = []
        for rel in self._walk():
            with open(os.path.join(self.cfg.workspace_root, rel), encoding="utf-8", errors="replace") as fh:
                for i, line in enumerate(fh, 1):
                    if rx.search(line):
                        hits.append(f"{rel}:{i}: {line.strip()[:160]}")
                        if len(hits) >= 50:
                            return "\n".join(hits) + "\n...(first 50 matches)"
        return "\n".join(hits) or f"No matches for '{query}'."

    def get_template(self, engine: str, pattern: str = "") -> str:
        if not pattern:
            return "Available templates: " + ", ".join(list_templates())
        t = get_template(engine, pattern)
        return t if t else f"No template '{engine}/{pattern}'. Available: {', '.join(list_templates())}"

    def write_file(self, path: str, content: str, reason: str) -> str:
        full = resolve_in_workspace(self.cfg.workspace_root, path)
        secrets = find_secrets(content)
        if secrets:
            raise SafetyError("Generated code appears to contain a hard-coded secret. Load it from config instead.")
        old = ""
        if os.path.exists(full):
            with open(full, encoding="utf-8", errors="replace") as fh:
                old = fh.read()
        if old == content:
            return "No change: the file already has this content."
        diff = "".join(difflib.unified_diff(old.splitlines(True), content.splitlines(True),
                                            fromfile=f"a/{path}", tofile=f"b/{path}"))
        if self.cfg.require_write_approval and not self.approve("write_file", {"path": path, "reason": reason, "diff": diff}):
            return "REJECTED by the developer. Ask what they would like changed, or propose a different approach."
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(content)
        added = sum(1 for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))
        return f"Wrote {path} ({added} lines added/changed)."

    def run_command(self, command: str) -> str:
        argv = check_command(command, self.cfg.allowed_commands)
        if self.cfg.require_write_approval and not self.approve("run_command", {"command": command}):
            return "REJECTED by the developer."
        try:
            p = subprocess.run(argv, cwd=self.cfg.workspace_root, capture_output=True, text=True,
                               timeout=self.cfg.command_timeout_s)
        except FileNotFoundError:
            return f"ERROR: '{argv[0]}' is not installed on this machine."
        except subprocess.TimeoutExpired:
            return f"ERROR: command timed out after {self.cfg.command_timeout_s}s."
        out = (p.stdout + p.stderr)[-4000:]   # keep the tail: build errors are usually at the end
        return f"exit code {p.returncode}\n{out}"


def to_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)
