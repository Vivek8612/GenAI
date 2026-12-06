# GameDev Code Agent

An agentic coding assistant that helps game developers (Unity, Unreal, Godot) write code blocks faster.
It reads the project, adapts studio-approved templates, writes complete files after the developer approves
the diff, runs builds and tests, and fixes its own errors. It is built on the ReAct loop
(Reason -> Act -> Observe) with production guardrails.

## Architecture

```
 Developer (CLI / VS Code / Rider via MCP)
        |
        v
 +--------------------+     tool schemas      +------------------------------+
 |  CodeAgent (ReAct) | --------------------> |  LLM (Azure OpenAI / OpenAI) |
 |  agent/core.py     | <-------------------- |  agent/llm.py                |
 +--------------------+   tool calls / answer +------------------------------+
   | step & token budget, loop guard, fallback, tracing
   v
 +---------------------------- ToolBox (agent/tools.py) ----------------------------+
 | detect_engine | list_files | search_code | read_file | get_template | write_file | run_command |
 +----------------------------------------------------------------------------------+
   | guardrails (agent/safety.py): workspace sandbox, protected folders, command allow-list,
   | secret scanning, untrusted-content wrapping, human approval for writes and commands
   v
 Game project on disk  (Assets/, Source/, *.gd)
```

| File | Role |
|---|---|
| `agent/config.py` | All settings from environment variables: model, limits, allow-list, sandbox root |
| `agent/prompts.py` | System prompt: workflow, engine-specific rules, safety rules |
| `agent/llm.py` | Azure OpenAI / OpenAI adapter plus `ScriptedLLM` fake for tests |
| `agent/tools.py` | Seven tools with JSON schemas; every failure is returned as text the model can act on |
| `agent/safety.py` | Guardrails |
| `agent/templates.py` | Studio code patterns (object pool, state machine, movement, UE component, Godot FSM) |
| `agent/core.py` | ReAct loop, stop conditions, loop guard, JSONL tracing, fallback |
| `cli.py` | Terminal app with diff-approval prompts and progress messages |
| `mcp_server.py` | Same tools exposed over MCP for VS Code, Claude Desktop, Cursor |
| `evals/` | Task set and harness scoring outcome, tool path and cost |
| `tests/` | 12 unit tests; run with no API key |

## Quick start

```bash
# 1. Offline demo (no API key): the agent builds a bullet object pool in the sample Unity project
python cli.py --workspace sample_project --demo

# 2. Unit tests
python -m unittest discover -s tests -v

# 3. Live use with Azure OpenAI
pip install -r requirements.txt
export AZURE_OPENAI_ENDPOINT=https://<your-resource>.openai.azure.com/
export AZURE_OPENAI_API_KEY=<key>          # or use managed identity
export AGENT_MODEL=<your-gpt-4o-deployment-name>
python cli.py --workspace /path/to/YourUnityProject

# 4. Use the tools from VS Code / Claude Desktop through MCP
AGENT_WORKSPACE=/path/to/YourUnityProject python mcp_server.py
```

Example requests:
- "Replace Instantiate/Destroy in Weapon.cs with an object pool."
- "Create an enemy AI state machine with Idle, Patrol and Chase."
- "Add a HealthComponent to the player that fires an event on death."
- "Why does my bullet move faster at high frame rates?"

## Build it yourself: step-by-step

| Step | Build | Concept you learn |
|---|---|---|
| 1 | `llm.py`: one function-calling request | Tool schemas, tool-call messages |
| 2 | `tools.py`: read_file, list_files, search_code | Narrow tools, errors as observations |
| 3 | `core.py`: the loop with max_steps | ReAct, stop conditions |
| 4 | `safety.py` + write_file with diff approval | Sandboxing, least privilege, human-in-the-loop |
| 5 | run_command + "fix your own build errors" | Self-correction from real feedback |
| 6 | Tracer + evals | Observability and regression testing |
| 7 | templates.py + engine rules in the prompt | Grounding output in studio conventions |
| 8 | mcp_server.py | Reusing tools across hosts with MCP |

## Production roadmap

1. **Code-aware retrieval (RAG over the codebase).** Chunk by class/method with tree-sitter, embed into
   Azure AI Search, and add a `semantic_code_search` tool so large projects work beyond regex search.
2. **Engine API docs as knowledge.** Index Unity/Unreal/Godot API docs for the engine version in use
   to reduce hallucinated APIs.
3. **Compile-check loop.** Unity: `dotnet build` on generated .csproj files or batch-mode `-quit` compile;
   Unreal: UnrealBuildTool; Godot: `--headless --check-only`.
4. **IDE integration.** VS Code extension or Rider plugin calling the MCP server; inline diff view.
5. **Model routing.** Small model for search/plan steps, large model for code generation.
6. **Prompt caching** of the system prompt and templates to cut cost and latency.
7. **Deployment.** Package the agent as a container on Azure Container Apps behind Entra ID;
   Key Vault + managed identity; Application Insights / OpenTelemetry for traces.
8. **Governance.** Licence check on generated code, retention policy for traces (they contain source code),
   per-studio template governance, and a kill switch.
9. **Metrics.** Acceptance rate of proposed diffs, build-pass rate after generation, edits per accepted diff,
   time-to-first-compile, cost per accepted change.

## Interview talking points

- Why an agent and not autocomplete: multi-file, project-aware changes where the next step depends on what
  the code search returned.
- Errors as observations, loop guard and step budget: how the agent recovers instead of crashing or looping.
- Prompt injection through source comments: file content is wrapped and marked as data, writes need approval.
- Evaluation: outcome checks (file exists, required APIs used, anti-patterns absent), path checks
  (right tools, forbidden tools avoided) and cost per task, run in CI.
- Trade-offs: full-file writes are simple and reviewable but costly for big files; next step is patch-based edits.
