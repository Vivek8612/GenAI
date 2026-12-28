"""The worked MCP server, week 4.

One server, two transports. From the root of your repository, where <bundle> is
where you unzipped the bundle, run it either way:

    uv run python <bundle>/programme/mcp_example/ticket_server.py           # stdio, the development default
    uv run python <bundle>/programme/mcp_example/ticket_server.py --http    # Streamable HTTP on 127.0.0.1:8104

The decorator surface is unchanged from the old fastmcp API. What changed in
mcp 2.0 is the import and the class name, which is what breaks every guide
written before it. A tool's docstring is its description, and that is what the
agent reads when it decides whether to call the tool.

Verified against mcp 2.0.0 on 27 August 2026, both transports.

Return a Pydantic model, not a bare dict. Both work, but only a declared
return type gives the tool an output schema, and without an output schema the
client receives `structured_content = None` and has to parse JSON out of the
text block. Proven on this server: a `-> Ticket` tool returns structured
content, the same tool written `-> dict` returns None.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone

from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel

srv = MCPServer("tickets")

VALID_PRIORITIES = ("low", "normal", "high")


class Ticket(BaseModel):
    ticket_id: str
    customer_id: str
    issue: str
    priority: str
    status: str
    created: str


class TicketList(BaseModel):
    tickets: list[Ticket]


# Stands in for a ticket system. A real one is a database call and nothing
# else about this file changes.
_TICKETS: dict[str, Ticket] = {}
_SEQ = 0


@srv.tool()
def create_ticket(customer_id: str, issue: str, priority: str = "normal") -> Ticket:
    """Create a support ticket for a customer. Priority is low, normal or high."""
    global _SEQ
    if priority not in VALID_PRIORITIES:
        # Rejecting loudly is the point. Week 4 asks you to prove your agent
        # reports a failed tool call rather than narrating a success.
        raise ValueError(f"priority must be one of {VALID_PRIORITIES}, got {priority!r}")
    _SEQ += 1
    ticket = Ticket(
        ticket_id=f"TCK-{_SEQ:04d}",
        customer_id=customer_id,
        issue=issue,
        priority=priority,
        status="open",
        created=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    _TICKETS[ticket.ticket_id] = ticket
    return ticket


@srv.tool()
def get_ticket(ticket_id: str) -> Ticket:
    """Return one ticket by its id."""
    ticket = _TICKETS.get(ticket_id)
    if ticket is None:
        raise ValueError(f"no ticket with id {ticket_id!r}")
    return ticket


@srv.tool()
def list_tickets(customer_id: str) -> TicketList:
    """List every ticket belonging to one customer."""
    return TicketList(tickets=[t for t in _TICKETS.values() if t.customer_id == customer_id])


if __name__ == "__main__":
    if "--http" in sys.argv:
        # Streamable HTTP. Not SSE: that transport is deprecated and the
        # course does not use it.
        srv.run(transport="streamable-http", host="127.0.0.1", port=8104)
    else:
        srv.run()
