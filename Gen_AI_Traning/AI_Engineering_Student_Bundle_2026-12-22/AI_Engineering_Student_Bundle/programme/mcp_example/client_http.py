"""The same server, same tools, over Streamable HTTP. From the root of your repository:

Terminal one:

    uv run python <bundle>/programme/mcp_example/ticket_server.py --http

Terminal two:

    uv run python <bundle>/programme/mcp_example/client_http.py

The only thing that changes between this file and client_stdio.py is the
transport and the two lines that open it. That is the point of running it
once: the session API above the transport is identical.

Any guide that sets an Mcp-Session-Id header predates the stateless HTTP
transport and does not apply.
"""
from __future__ import annotations

import asyncio
import json

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = "http://127.0.0.1:8104/mcp"


def payload(result) -> dict:
    if result.structured_content is not None:
        return result.structured_content
    return json.loads(result.content[0].text)


async def main() -> None:
    async with streamable_http_client(URL) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("tools:", [t.name for t in tools.tools])

            created = await session.call_tool(
                "create_ticket",
                {"customer_id": "CUST-2002", "issue": "refund not received", "priority": "normal"},
            )
            print("create_ticket:", payload(created))

            listed = await session.call_tool("list_tickets", {"customer_id": "CUST-2002"})
            print("list_tickets:", payload(listed))


if __name__ == "__main__":
    asyncio.run(main())
