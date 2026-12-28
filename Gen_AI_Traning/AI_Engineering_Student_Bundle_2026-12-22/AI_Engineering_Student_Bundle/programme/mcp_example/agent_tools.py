"""Week 4B. The ticket server's MCP tools, as LangChain tools for create_agent.

    uv run python <bundle>/programme/mcp_example/agent_tools.py   # from your repository root; no model

To use it in your code, copy this file and ticket_server.py into a folder of their
own, such as support-agent/mcp_tools/, never one with a module called mcp.py in it.

Uses the mcp 2.0 client in the lockfile (don't add langchain-mcp-adapters). The
session stays open for the `async with` block, so tickets persist between calls.
"""
from __future__ import annotations

import asyncio, contextlib, json, pathlib, sys

from langchain_core.tools import StructuredTool, ToolException
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

SERVER = pathlib.Path(__file__).with_name("ticket_server.py")


def as_langchain_tool(session: ClientSession, tool) -> StructuredTool:
    async def call(**arguments):
        result = await session.call_tool(tool.name, arguments)
        text = "\n".join(getattr(c, "text", "") for c in result.content)
        if result.is_error:  # a rejected call is not an exception, so make it one
            raise ToolException(text)  # the agent is told it failed
        return text if result.structured_content is None else json.dumps(result.structured_content)
    return StructuredTool(name=tool.name, description=tool.description or "", coroutine=call,
                          args_schema=tool.input_schema, handle_tool_error=True)


@contextlib.asynccontextmanager
async def ticket_tools(server: pathlib.Path = SERVER):
    params = StdioServerParameters(command=sys.executable, args=[str(server)])
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        yield [as_langchain_tool(session, t) for t in (await session.list_tools()).tools]


async def demo() -> None:
    async with ticket_tools() as tools:
        for t in tools:
            print(f"{t.name}: {json.dumps(t.args_schema)}")
        create = next(t for t in tools if t.name == "create_ticket")
        print("create_ticket ->", await create.ainvoke(
            {"customer_id": "CUST-1001", "issue": "parcel not delivered", "priority": "high"}))
        print("bad priority  ->", await create.ainvoke(
            {"customer_id": "CUST-1001", "issue": "test", "priority": "URGENT"}))


if __name__ == "__main__":
    asyncio.run(demo())
