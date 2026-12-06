"""Central configuration. Values come from environment variables so secrets do not live in code."""
# OS reads environment variables and converts relative paths to absolute paths.
import os
# Dataclasses and field provide a concise typed configuration class with tuple factories.
from dataclasses import dataclass, field


@dataclass
class AgentConfig:
    # Model settings (Azure OpenAI or OpenAI-compatible endpoint)
    provider: str = os.getenv("AGENT_PROVIDER", "azure")          # "azure" | "openai"
    model: str = os.getenv("AGENT_MODEL", "gpt-4o")              # deployment name on Azure
    fast_model: str = os.getenv("AGENT_FAST_MODEL", "gpt-4o-mini")
    temperature: float = float(os.getenv("AGENT_TEMPERATURE", "0.1"))

    # Control-loop limits (stop conditions)
    max_steps: int = int(os.getenv("AGENT_MAX_STEPS", "12"))
    max_tokens_budget: int = int(os.getenv("AGENT_TOKEN_BUDGET", "60000"))
    max_repeat_calls: int = 2          # identical tool call allowed this many times

    # Workspace sandbox: the agent can only touch files under this folder
    workspace_root: str = os.path.abspath(os.getenv("AGENT_WORKSPACE", "."))
    max_file_bytes: int = 200_000

    # Commands the agent may run (prefix allow-list). Edit per studio.
    allowed_commands: tuple = field(default_factory=lambda: (
        "dotnet build", "dotnet test",                 # Unity / C# class libraries
        "python -m unittest", "pytest",               # tooling scripts
        "godot --headless --check-only",              # Godot script check
        "git status", "git diff",
    ))
    command_timeout_s: int = 120

    # Human-in-the-loop: require approval before writing files or running commands
    require_write_approval: bool = os.getenv("AGENT_AUTO_APPROVE", "0") != "1"

    # Tracing
    trace_dir: str = os.getenv("AGENT_TRACE_DIR", ".agent_traces")
