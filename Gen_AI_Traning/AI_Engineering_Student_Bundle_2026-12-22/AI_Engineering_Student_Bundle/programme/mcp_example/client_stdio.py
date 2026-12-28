"""The smallest working MCP client, over stdio. From the root of your repository:

    uv run python <bundle>/programme/mcp_example/client_stdio.py

The client launches the server as a subprocess and speaks to it over the
process pipes. Nothing listens on a port, which is why stdio is the right
transport while you are developing.
"""
from __future__ import annotations

import asyncio
import json
import pathlib
import sys

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

SERVER = pathlib.Path(__file__).with_name("ticket_server.py")


def payload(result) -> dict:
    """Read a tool result.

    `structured_content` is populated only when the tool declares a return
    type. Every tool on this server does, so the first branch is the one that
    runs. The fallback is here because a tool written `-> dict` returns None
    and its JSON arrives in the text block instead.
    """
    if result.structured_content is not None:
        return result.structured_content
    return json.loads(result.content[0].text)


async def main() -> None:
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("tools:", [t.name for t in tools.tools])

            created = await session.call_tool(
                "create_ticket",
                {"customer_id": "CUST-1001", "issue": "parcel not delivered", "priority": "high"},
            )
            print("create_ticket:", payload(created))

            ticket_id = payload(created)["ticket_id"]
            fetched = await session.call_tool("get_ticket", {"ticket_id": ticket_id})
            print("get_ticket:", payload(fetched))

            # A rejected call comes back as is_error, not as an exception on
            # your side. Your agent has to read this and say so, rather than
            # reporting a ticket it never created.
            bad = await session.call_tool(
                "create_ticket",
                {"customer_id": "CUST-1001", "issue": "test", "priority": "URGENT"},
            )
            print("invalid priority -> is_error:", bad.is_error)
            print("                   message:", bad.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())
