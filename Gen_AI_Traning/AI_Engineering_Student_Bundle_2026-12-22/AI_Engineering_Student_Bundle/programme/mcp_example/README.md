# The worked MCP server and client

One worked example for week 4: a server and a client, over stdio and over
Streamable HTTP, pinned to the versions in the lockfile.

Verified end to end on 27 August 2026 against `mcp` 2.0.0, both transports, and
re-run on 25 November 2026.

Run these from the root of your repository, so they use your environment.
`<bundle>` is wherever you unzipped `AI_Engineering_Student_Bundle`:

    uv run python <bundle>/programme/mcp_example/client_stdio.py              # launches the server itself

    uv run python <bundle>/programme/mcp_example/ticket_server.py --http      # terminal one
    uv run python <bundle>/programme/mcp_example/client_http.py               # terminal two

Measured output, stdio:

    tools: ['create_ticket', 'get_ticket', 'list_tickets']
    create_ticket: {'ticket_id': 'TCK-0001', ...}
    get_ticket: {'ticket_id': 'TCK-0001', ...}
    invalid priority -> is_error: True
                       message: Error executing tool create_ticket: priority
                                must be one of ('low', 'normal', 'high'), got 'URGENT'

## Four things that break a guide written before mcp 2.0

The first is in the participant guide already. The other three are not, because
they only appear once you read a result rather than just make a call, and they
each cost a working morning.

| Old | Current | What you see if you use the old one |
|---|---|---|
| `from mcp.server.fastmcp import FastMCP` | `from mcp.server.mcpserver import MCPServer` | `ModuleNotFoundError` |
| `result.structuredContent` | `result.structured_content` | `AttributeError`, with a "did you mean" hint |
| `result.isError` | `result.is_error` | `AttributeError` |
| `from mcp.client.streamable_http import streamablehttp_client` | `streamable_http_client` | `ImportError`, with a "did you mean" hint |

The Streamable HTTP transport also yields **two** values now, `(read, write)`.
Older code unpacks three and fails on the arity, not on the connection, which
sends people looking at the server.

## Declare a return type, or structured content is empty

A tool written `-> dict` returns `structured_content = None`, and its JSON
arrives as text in `result.content[0].text`. A tool that returns a Pydantic
model gets an output schema, and `structured_content` is populated.

Measured on this server, same call, only the annotation differing:

    -> Ticket   structured_content = {'ticket_id': 'TCK-1', 'status': 'open'}
    -> dict     structured_content = None

Both are legal. The typed version is better, because the schema is what tells
the agent what shape to expect. `client_stdio.py` reads `structured_content`
first and falls back to parsing the text block, so it works against either.

## A rejected call is not an exception

`create_ticket` raises `ValueError` on a bad priority. The client does not see
an exception. It sees `is_error = True` and the message in the text block. An
agent that ignores this will tell the customer a ticket was created, and week 4
asks you to prove your agent doesn't.

## Giving the ticket tools to your agent (4B)

`agent_tools.py` connects to `ticket_server.py` over stdio, lists its tools, and
returns each one as a LangChain `StructuredTool` whose arguments come from the
tool's MCP input schema. Pass the list to `create_agent` like any other tools.
It uses the `mcp` client already in the lockfile, so don't add
`langchain-mcp-adapters`.

To use it in your own code, copy `agent_tools.py` and `ticket_server.py` into a
folder of their own, `support-agent/mcp_tools/`. `agent_tools.py` starts the server
from the file beside it. Don't put them in `app/`, and never name a module of your
own `mcp.py`: the server would import it instead of the MCP SDK and die with
`No module named 'mcp.server'`. Then, with your key and model set in `.env`,
inside an `async` function:

    from langchain.agents import create_agent
    from mcp_tools.agent_tools import ticket_tools
    from app.llm import chat_model   # from the repository skeleton

    async with ticket_tools() as tools:
        agent = create_agent(chat_model(), tools=tools)
        result = await agent.ainvoke({"messages": [{"role": "user", "content": "..."}]})

Without the skeleton's `app/llm.py`, pass the model object yourself:
`ChatOpenAI(model="gpt-4o-mini")` from `langchain_openai`, or
`ChatAnthropic(model="claude-haiku-5-5")` from `langchain_anthropic`.

Use the agent inside the `async with` block. The server keeps its tickets only
while that session is open. The tools are async, so call `await agent.ainvoke`.
`agent.invoke` fails with "StructuredTool does not support sync invocation".

A rejected call comes back to the agent as a tool message with
`status="error"` and the server's message, not as a ticket. That's the case
above, handled for you. Your agent still has to tell the user.

Check it without a model or a key, from the root of your repository:

    uv run python <bundle>/programme/mcp_example/agent_tools.py

Measured output:

    create_ticket: {"properties": {"customer_id": ..., "issue": ..., "priority": {"default": "normal", ...}}, "required": ["customer_id", "issue"], ...}
    get_ticket: {"properties": {"ticket_id": ...}, "required": ["ticket_id"], ...}
    list_tickets: {"properties": {"customer_id": ...}, "required": ["customer_id"], ...}
    create_ticket -> {"ticket_id": "TCK-0001", "customer_id": "CUST-1001", "issue": "parcel not delivered", "priority": "high", "status": "open", ...}
    bad priority  -> Error executing tool create_ticket: priority must be one of ('low', 'normal', 'high'), got 'URGENT'
