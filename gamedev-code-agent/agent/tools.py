"""Tool registry. Each tool has a narrow job, typed JSON inputs, clear errors, and sandboxed access."""
# difflib creates a human-readable unified diff before file writes.
import difflib
# fnmatch filters discovered files with shell-style glob patterns.
import fnmatch
# json serializes objects for the generic JSON tool interface.
import json
# os walks directories and performs file and process-path operations.
import os
# re compiles and executes regular-expression code searches.
import re
# subprocess runs approved build/test commands without a shell.
import subprocess

# AgentConfig supplies workspace, budget, approval, and command settings.
from .config import AgentConfig
# Safety helpers enforce workspace boundaries, command allow-listing, and secret checks.
from .safety import (SafetyError, check_command, find_secrets,
                     resolve_in_workspace, wrap_untrusted)
# Template helpers return curated engine patterns.
from .templates import get_template, list_templates

# CODE_EXT limits discovery and search to source/configuration files.
CODE_EXT = (".cs", ".cpp", ".h", ".hpp", ".gd", ".py", ".shader", ".hlsl", ".json", ".md")


class ToolBox:
    """Holds the tools plus the context they need (config, approval callback)."""

    def __init__(self, config: AgentConfig, approve=None):
        # Keep the runtime configuration for workspace and approval decisions.
        self.cfg = config
        # approve(kind, details) -> bool. Default: deny, so writes never happen silently.
        # Default approval to an always-false callback unless a host supplies a user confirmation function.
        self.approve = approve or (lambda kind, details: False)
        # Register each tool with its implementation, description, and argument properties.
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
        # Declare required arguments separately because each tool accepts a different schema.
        self._required = {"read_file": ["path"], "search_code": ["query"], "write_file": ["path", "content", "reason"],
                          "run_command": ["command"], "get_template": ["engine"]}

    # ---------- schema for the model ----------
    def schemas(self) -> list:
        # Build the OpenAI/MCP-style function list from the internal registry.
        out = []
        for name, (_, desc, props) in self._registry.items():
            # Convert tool metadata into a function schema with required fields.
            out.append({"type": "function", "function": {
                "name": name, "description": desc,
                "parameters": {"type": "object", "properties": props,
                               "required": self._required.get(name, []), "additionalProperties": False}}})
        # Return all schemas to the model adapter.
        return out

    def call(self, name: str, args: dict) -> str:
        """Run a tool. Every failure comes back as text the model can act on, never as a crash."""
        if name not in self._registry:
            # Report unknown tool names rather than invoking arbitrary code.
            return f"ERROR: unknown tool '{name}'. Available: {', '.join(self._registry)}"
        # Validate required keys before dispatching.
        missing = [r for r in self._required.get(name, []) if r not in args]
        if missing:
            return f"ERROR: missing required argument(s): {', '.join(missing)}"
        try:
            # Dispatch by name and expand the argument dictionary into keyword parameters.
            return self._registry[name][0](**args)
        except SafetyError as e:
            # Return sandbox/allow-list failures as observations the model can understand.
            return f"BLOCKED: {e}"
        except TypeError as e:
            # Report schema/type mismatches without raising an exception.
            return f"ERROR: bad arguments for {name}: {e}"
        except Exception as e:  # noqa: BLE001
            # Convert unexpected implementation failures into bounded, informative text.
            return f"ERROR: {type(e).__name__}: {e}"

    # ---------- tools ----------
    def detect_engine(self) -> str:
        # Read the immediate workspace entries used to identify an engine.
        root = self.cfg.workspace_root
        entries = set(os.listdir(root))
        if "ProjectSettings" in entries and os.path.isdir(os.path.join(root, "Assets")):
            # Unity projects have ProjectSettings and Assets directories.
            return "unity (C#). Scripts usually live under Assets/Scripts."
        if any(e.endswith(".uproject") for e in entries):
            # Unreal projects have a top-level .uproject file.
            return "unreal (C++). Source lives under Source/<Module>."
        if "project.godot" in entries:
            # Godot projects have a project.godot file.
            return "godot (GDScript)."
        # Ask the user instead of guessing when no known marker is present.
        return "unknown engine. Ask the developer which engine they use."

    def _walk(self):
        # Exclude generated, source-control, dependency, and cache directories.
        skip = {".git", "Library", "Temp", "Obj", "obj", "Intermediate", "Binaries", ".godot", "node_modules"}
        for d, dirs, files in os.walk(self.cfg.workspace_root):
            # Prune skipped directories before os.walk descends into them.
            dirs[:] = [x for x in dirs if x not in skip]
            for f in files:
                if f.endswith(CODE_EXT):
                    # Yield a normalized relative path for stable cross-platform reporting.
                    yield os.path.relpath(os.path.join(d, f), self.cfg.workspace_root).replace("\\", "/")

    def list_files(self, pattern: str = "*") -> str:
        # Match the supplied glob against each discovered basename.
        files = [f for f in self._walk() if fnmatch.fnmatch(os.path.basename(f), pattern)]
        if not files:
            # Return a clear result for empty searches.
            return f"No files match '{pattern}'."
        # Sort, cap output at 200 files, and mark truncation.
        return "\n".join(sorted(files)[:200]) + ("\n...(truncated)" if len(files) > 200 else "")

    def read_file(self, path: str) -> str:
        # Resolve the path through the workspace and protected-folder safety checks.
        full = resolve_in_workspace(self.cfg.workspace_root, path)
        if not os.path.isfile(full):
            # Report missing files and suggest discovering valid paths.
            return f"ERROR: file '{path}' not found. Use list_files to see what exists."
        if os.path.getsize(full) > self.cfg.max_file_bytes:
            # Prevent oversized reads that would consume too much context.
            return f"ERROR: '{path}' is too large to read whole. Use search_code to find the relevant part."
        with open(full, encoding="utf-8", errors="replace") as fh:
            # Add a line number and column-style separator to every source line.
            numbered = "".join(f"{i + 1:4}| {line}" for i, line in enumerate(fh))
        # Mark file contents as untrusted data before returning them to the model.
        return wrap_untrusted(numbered)

    def search_code(self, query: str) -> str:
        try:
            # Compile the requested regular expression once.
            rx = re.compile(query)
        except re.error as e:
            # Convert invalid regex syntax into an actionable model observation.
            return f"ERROR: invalid regex: {e}"
        # Collect at most 50 matching lines across the codebase.
        hits = []
        for rel in self._walk():
            with open(os.path.join(self.cfg.workspace_root, rel), encoding="utf-8", errors="replace") as fh:
                for i, line in enumerate(fh, 1):
                    if rx.search(line):
                        # Format each hit as relative path, line number, and truncated line text.
                        hits.append(f"{rel}:{i}: {line.strip()[:160]}")
                        if len(hits) >= 50:
                            # Stop once the result cap is reached.
                            return "\n".join(hits) + "\n...(first 50 matches)"
        # Return matches or an explicit no-result message.
        return "\n".join(hits) or f"No matches for '{query}'."

    def get_template(self, engine: str, pattern: str = "") -> str:
        if not pattern:
            # With no pattern, return the catalogue instead of a specific template.
            return "Available templates: " + ", ".join(list_templates())
        # Look up the engine/pattern pair case-insensitively.
        t = get_template(engine, pattern)
        # Return the template or list valid alternatives.
        return t if t else f"No template '{engine}/{pattern}'. Available: {', '.join(list_templates())}"

    def write_file(self, path: str, content: str, reason: str) -> str:
        # Resolve and validate the destination path.
        full = resolve_in_workspace(self.cfg.workspace_root, path)
        # Scan proposed content for secret patterns before any write occurs.
        secrets = find_secrets(content)
        if secrets:
            raise SafetyError("Generated code appears to contain a hard-coded secret. Load it from config instead.")
        # Read the existing file, if present, to calculate and compare a diff.
        old = ""
        if os.path.exists(full):
            with open(full, encoding="utf-8", errors="replace") as fh:
                old = fh.read()
        if old == content:
            # Avoid rewriting unchanged files and notify the model.
            return "No change: the file already has this content."
        # Build a unified diff with source and destination labels.
        diff = "".join(difflib.unified_diff(old.splitlines(True), content.splitlines(True),
                                            fromfile=f"a/{path}", tofile=f"b/{path}"))
        if self.cfg.require_write_approval and not self.approve("write_file", {"path": path, "reason": reason, "diff": diff}):
            # Respect human approval and report rejection without modifying disk.
            return "REJECTED by the developer. Ask what they would like changed, or propose a different approach."
        # Create any missing parent directories after approval and safety checks.
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            # Replace the file completely with the supplied content.
            fh.write(content)
        # Count diff lines marked as additions or changes for the status message.
        added = sum(1 for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))
        return f"Wrote {path} ({added} lines added/changed)."

    def run_command(self, command: str) -> str:
        # Parse and verify the command against the configured allow-list.
        argv = check_command(command, self.cfg.allowed_commands)
        if self.cfg.require_write_approval and not self.approve("run_command", {"command": command}):
            # Require approval before launching even allow-listed commands.
            return "REJECTED by the developer."
        try:
            # Run directly with argv, capturing output and enforcing a timeout.
            p = subprocess.run(argv, cwd=self.cfg.workspace_root, capture_output=True, text=True,
                               timeout=self.cfg.command_timeout_s)
        except FileNotFoundError:
            # Report missing executables clearly.
            return f"ERROR: '{argv[0]}' is not installed on this machine."
        except subprocess.TimeoutExpired:
            # Report timeout separately with the configured limit.
            return f"ERROR: command timed out after {self.cfg.command_timeout_s}s."
        # Keep only the tail because build errors usually appear near the end.
        out = (p.stdout + p.stderr)[-4000:]   # keep the tail: build errors are usually at the end
        # Return exit status followed by captured output.
        return f"exit code {p.returncode}\n{out}"


def to_json(obj) -> str:
    # Serialize arbitrary objects for JSON clients while preserving Unicode.
    return json.dumps(obj, ensure_ascii=False)
