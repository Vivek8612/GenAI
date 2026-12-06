"""Expose the same tools over the Model Context Protocol so any MCP client
(VS Code / GitHub Copilot agent mode, Claude Desktop, Cursor, your own agent) can use them.
Requires `pip install mcp`.  Run:  AGENT_WORKSPACE=path/to/project python mcp_server.py
Write approval is handled by the MCP client's own tool-approval prompt."""
from mcp.server.fastmcp import FastMCP

from agent.config import AgentConfig
from agent.tools import ToolBox
from agent.templates import list_templates

cfg = AgentConfig(require_write_approval=False)   # the MCP host asks the user before each tool call
box = ToolBox(cfg)
mcp = FastMCP("gamedev-code-tools")


@mcp.tool()
def detect_engine() -> str:
    """Detect which game engine the project uses (Unity, Unreal, Godot)."""
    return box.call("detect_engine", {})


@mcp.tool()
def list_files(pattern: str = "*") -> str:
    """List code files in the project, optionally filtered by a glob like '*.cs'."""
    return box.call("list_files", {"pattern": pattern})


@mcp.tool()
def read_file(path: str) -> str:
    """Read a project file with line numbers."""
    return box.call("read_file", {"path": path})


@mcp.tool()
def search_code(query: str) -> str:
    """Regex search across the project's code files."""
    return box.call("search_code", {"query": query})


@mcp.tool()
def get_template(engine: str, pattern: str = "") -> str:
    """Get a studio-approved code template (e.g. unity/object_pool)."""
    return box.call("get_template", {"engine": engine, "pattern": pattern})


@mcp.tool()
def write_file(path: str, content: str, reason: str) -> str:
    """Create or overwrite a project file (sandboxed, secret-scanned)."""
    return box.call("write_file", {"path": path, "content": content, "reason": reason})


@mcp.resource("templates://list")
def templates() -> str:
    """Catalogue of studio templates (read-only context)."""
    return "\n".join(list_templates())


@mcp.prompt()
def new_gameplay_feature(feature: str) -> str:
    """Reusable prompt: plan and implement a gameplay feature the studio way."""
    return (f"Implement this gameplay feature: {feature}. First detect the engine and read related code, "
            f"then adapt a template if one fits, write complete files, and summarise how to wire it up in the editor.")


if __name__ == "__main__":
    mcp.run()   # stdio transport
