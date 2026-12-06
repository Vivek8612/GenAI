"""Expose the same tools over the Model Context Protocol so any MCP client
(VS Code / GitHub Copilot agent mode, Claude Desktop, Cursor, your own agent) can use them.
Requires `pip install mcp`.  Run:  AGENT_WORKSPACE=path/to/project python mcp_server.py
Write approval is handled by the MCP client's own tool-approval prompt."""
"""Import the MCP framework used to register tools, resources, and prompts."""
from mcp.server.fastmcp import FastMCP

# Reuse the central configuration implementation.
from agent.config import AgentConfig
# Reuse the sandboxed ToolBox implementation instead of duplicating tool logic.
from agent.tools import ToolBox
# Expose the built-in template catalogue as an MCP resource.
from agent.templates import list_templates

# Disable write approval inside ToolBox because the MCP host itself must approve tool calls.
cfg = AgentConfig(require_write_approval=False)   # the MCP host asks the user before each tool call
# Create one shared toolbox instance for all MCP handlers.
box = ToolBox(cfg)
# Name this MCP server so clients can identify it.
mcp = FastMCP("gamedev-code-tools")


@mcp.tool()
def detect_engine() -> str:
    """Detect which game engine the project uses (Unity, Unreal, Godot)."""
    # Delegate engine detection to the same guarded implementation used by the CLI.
    return box.call("detect_engine", {})


@mcp.tool()
def list_files(pattern: str = "*") -> str:
    """List code files in the project, optionally filtered by a glob like '*.cs'."""
    # Pass the optional glob to the shared file-listing tool.
    return box.call("list_files", {"pattern": pattern})


@mcp.tool()
def read_file(path: str) -> str:
    """Read a project file with line numbers."""
    # Pass the relative path to the sandboxed file reader.
    return box.call("read_file", {"path": path})


@mcp.tool()
def search_code(query: str) -> str:
    """Regex search across the project's code files."""
    # Pass the regular expression to the shared code search implementation.
    return box.call("search_code", {"query": query})


@mcp.tool()
def get_template(engine: str, pattern: str = "") -> str:
    """Get a studio-approved code template (e.g. unity/object_pool)."""
    # Route both engine and optional pattern to the template registry.
    return box.call("get_template", {"engine": engine, "pattern": pattern})


@mcp.tool()
def write_file(path: str, content: str, reason: str) -> str:
    """Create or overwrite a project file (sandboxed, secret-scanned)."""
    # Route the complete proposed file and audit reason to the shared writer.
    return box.call("write_file", {"path": path, "content": content, "reason": reason})


@mcp.resource("templates://list")
def templates() -> str:
    """Catalogue of studio templates (read-only context)."""
    # Join template names into newline-separated read-only resource text.
    return "\n".join(list_templates())


@mcp.prompt()
def new_gameplay_feature(feature: str) -> str:
    """Reusable prompt: plan and implement a gameplay feature the studio way."""
    # Build a concrete instruction that asks for engine detection, code reuse, editing, and summary.
    return (f"Implement this gameplay feature: {feature}. First detect the engine and read related code, "
            f"then adapt a template if one fits, write complete files, and summarise how to wire it up in the editor.")


if __name__ == "__main__":
    # Start the stdio MCP transport when executed as a script.
    mcp.run()   # stdio transport
