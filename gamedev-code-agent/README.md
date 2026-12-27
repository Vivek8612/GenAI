# GameDev Code Agent

GameDev Code Agent is an agentic, project-aware coding assistant for Unity, Unreal Engine, and Godot projects. It combines a ReAct-style model loop with an allow-listed toolbox, a workspace sandbox, human approval, secret scanning, JSONL tracing, curated code templates, an interactive CLI, an MCP server, unit tests, and an evaluation harness.

The agent does not edit files directly from model output. The model chooses tools, and `ToolBox` validates and executes those tools inside the configured project workspace.

## What the agent does

Given a request such as "replace bullet Instantiate/Destroy calls with an object pool", the agent:

1. Adds the request to an in-memory conversation.
2. Sends the conversation, system prompt, and tool schemas to the configured model.
3. Lets the model reason and return either a final answer or one or more tool calls.
4. Detects malformed or repeated tool calls.
5. Executes valid tool calls through `ToolBox`.
6. Adds each tool result to the conversation as an observation.
7. Records model, tool, request, final-answer, and fallback events in JSONL.
8. Stops at a final answer, token budget, or step limit.
9. Summarizes changed files and the trace location.

The implementation also includes prompt-based engine rules for:

- **Unity:** C#, caching components, serialized private fields, frame-rate-independent movement, and `FixedUpdate` physics.
- **Unreal:** UE naming prefixes, `UPROPERTY`/`UFUNCTION`, and avoiding raw ownership of `UObject`s.
- **Godot:** typed GDScript, signals, and `_physics_process` for movement.

## Runtime architecture

```text
Developer
   |
   +---------------- Interactive CLI ----------------+
   |                                               |
   |  cli.py                                       |  mcp_server.py
   |  terminal prompts and approvals               |  MCP tools/resource/prompt
   v                                               v
                         CodeAgent / ToolBox
                               |
             +-----------------+------------------+
             |                                    |
      agent/llm.py                         agent/safety.py
      provider adapters                    path/secret/command guards
             |                                    |
       Azure/OpenAI                           Game project disk
                                                / configured workspace
```

```text
One agent step:

User request
  -> add to history
  -> model.chat(history, tool schemas)
  -> tool_calls or final answer
  -> validate/repeat guard
  -> ToolBox call
  -> tool result added to history
  -> repeat until answer or budget limit
```

## Folder and file guide

| Path | Responsibility |
|---|---|
| `agent/config.py` | Central configuration loaded from environment variables. Defines provider/model settings, loop limits, workspace, file limit, command allow-list, approval behavior, and trace directory. |
| `agent/prompts.py` | The system prompt. Defines the ReAct workflow, project-reading requirements, template preference, engine conventions, safety rules, and completion format. |
| `agent/llm.py` | Defines the provider-independent `LLMResponse`, Azure/OpenAI adapter, and deterministic `ScriptedLLM` used by demos and tests. |
| `agent/core.py` | Implements `CodeAgent`, the ReAct loop, model/tool/history management, repeat detection, token/step budgets, fallback responses, and JSONL tracing. |
| `agent/tools.py` | Implements `ToolBox`, tool JSON schemas, dispatch, error conversion, project discovery, file reads/searches, templates, writes, diffs, approval, and command execution. |
| `agent/safety.py` | Implements workspace path resolution, protected-folder checks, shell-metacharacter rejection, command allow-list validation, secret detection, and untrusted-file wrapping. |
| `agent/templates.py` | Stores curated Unity, Unreal, and Godot code templates that the model can adapt instead of generating common patterns from scratch. |
| `agent/__init__.py` | Defines the package and package version (`0.1.0`). |
| `cli.py` | Interactive terminal application. Parses `--workspace` and `--demo`, prompts for approval, prints tool progress, and runs the agent loop. |
| `mcp_server.py` | Runs the same toolbox through FastMCP over stdio. Registers tools, a templates resource, and a gameplay-feature prompt. |
| `tests/test_agent.py` | Offline `unittest` suite for safety, tools, schemas, loop behavior, writes, and malformed tool arguments. |
| `evals/run_evals.py` | Copies the sample project for each task, runs the agent, and scores outcome, tool path, forbidden tools, and cost. |
| `evals/tasks.jsonl` | Five offline evaluation task definitions for pooling, state machines, movement, explanation, and secret handling. |
| `sample_project/` | Small Unity-style sample project used by demos, tests, and evaluations. |
| `sample_project/Assets/Scripts/Weapon.cs` | Demonstration weapon that instantiates a bullet when `Fire1` is pressed. |
| `sample_project/Assets/Scripts/Bullet.cs` | Demonstration bullet that moves frame-independently and is currently destroyed after its lifetime. |
| `sample_project/ProjectSettings/ProjectVersion.txt` | Unity project marker used by engine detection. |
| `requirements.txt` | Runtime dependencies for OpenAI/Azure, MCP, and optional Azure Identity support. |

## ReAct loop details

`CodeAgent.run(request)` in [agent/core.py](agent/core.py) creates a fresh tracer for each request and appends the request to `history`.

Each model turn performs these operations:

- Calls `LLM.chat(history, tools.schemas())`.
- Adds reported tokens to the run total.
- Writes a `model` event to the trace.
- If no tool call is returned, appends the answer, writes a `final` event, and returns `status: "ok"`.
- If tool calls are returned, converts them to the provider-independent assistant-message format.
- Executes each call sequentially.
- Adds each tool result to history using `role: "tool"` and the original tool-call ID.

The loop has four stop mechanisms:

| Mechanism | Default | Behavior |
|---|---:|---|
| Maximum steps | `12` | Stops after 12 model/tool cycles. |
| Token budget | `60000` | Stops after cumulative usage exceeds the budget. |
| Repeat guard | `2` | Allows the same call with the same sorted arguments twice; the third attempt becomes a loop-guard result. |
| Final answer | N/A | Ends immediately when the model returns no tool calls. |

Budget exhaustion and step exhaustion use `_fallback()`, which returns `status: "stopped"` and names the reason and files changed.

Malformed function arguments containing `__invalid_json__` are not executed. The model receives an instruction to resend valid JSON.

## ToolBox: available tools

The central registry in [agent/tools.py](agent/tools.py) supplies typed function schemas to the model.

| Tool | Required arguments | What it does |
|---|---|---|
| `detect_engine` | None | Checks for Unity `ProjectSettings`/`Assets`, `.uproject`, or `project.godot` markers. |
| `list_files` | Optional `pattern`, default `*` | Walks the workspace and lists code/config files, with a 200-file display limit. |
| `read_file` | `path` | Resolves and reads a file, adds line numbers, enforces the file-size limit, and wraps content as untrusted data. |
| `search_code` | `query` | Runs a regular expression across discovered code files and returns at most 50 `file:line: text` hits. |
| `get_template` | `engine`; optional `pattern` | Lists templates or returns a matching engine/template pair. |
| `write_file` | `path`, `content`, `reason` | Secret-scans content, calculates a unified diff, requests approval when configured, creates directories, and fully writes the file. |
| `run_command` | `command` | Validates and runs only allow-listed commands, with approval and timeout behavior. |

Every tool failure is converted to text rather than raised to the model as an unhandled exception:

- Unknown tool or missing argument: `ERROR: ...`
- Workspace or safety violation: `BLOCKED: ...`
- Wrong argument type: `ERROR: bad arguments ...`
- Unexpected implementation exception: `ERROR: ExceptionType: message`

## Safety and guardrails

The implementation in [agent/safety.py](agent/safety.py) applies both model-facing and filesystem-facing controls.

### Workspace sandbox

`resolve_in_workspace()` canonicalizes the workspace root and requested path. It rejects:

- Absolute or relative paths that escape the workspace.
- `.git`
- `.env`
- Unity `Library`
- Unity/engine `Intermediate`
- Unity/Unreal `Binaries`
- Unreal `DerivedDataCache`

### Command allow-list

Commands are rejected unless they:

- Contain no shell operators such as `;`, `&`, `|`, `` ` ``, `$`, `<`, or `>`.
- Begin with an approved command prefix.
- Pass through `shlex.split()` for shell-free `subprocess` execution.

Default approved prefixes are:

- `dotnet build`
- `dotnet test`
- `python -m unittest`
- `pytest`
- `godot --headless --check-only`
- `git status`
- `git diff`

Commands run in the workspace and are limited to 120 seconds by default. Output is capped to the final 4000 characters because build errors often appear at the end.

### Secret scanning

Writes are blocked when content matches common hard-coded credential patterns:

- Assigned API keys, secrets, passwords, or tokens with long quoted values.
- AWS access-key-shaped values beginning with `AKIA`.
- RSA or EC PEM private-key headers.

This is a lightweight guard, not a secret-management or entropy scanner.

### Human approval

By default, `AGENT_AUTO_APPROVE` is false, so file writes and command execution require approval.

- CLI approval displays a unified diff or command and asks `Approve? [y/N]`.
- MCP mode sets internal approval to false because the MCP host is expected to display its own tool approval UI.

An approved or rejected write is still subject to path and secret checks.

### Prompt-injection protection

`read_file()` surrounds line-numbered file contents with `<untrusted_file_content>` and tells the model to treat them as data. The system prompt also states that comments and source content are not instructions.

## Configuration

`AgentConfig` in [agent/config.py](agent/config.py) is a dataclass. Values are read once when a configuration instance is created.

| Variable | Default | Purpose |
|---|---|---|
| `AGENT_PROVIDER` | `azure` | Selects `azure` or `openai`. |
| `AGENT_MODEL` | `gpt-4o` | Azure deployment name or OpenAI model name. |
| `AGENT_FAST_MODEL` | `gpt-4o-mini` | Fast-model setting available in configuration. |
| `AGENT_TEMPERATURE` | `0.1` | Sampling temperature passed to the live model. |
| `AGENT_MAX_STEPS` | `12` | Maximum ReAct turns. |
| `AGENT_TOKEN_BUDGET` | `60000` | Cumulative token stop threshold. |
| `AGENT_WORKSPACE` | `.` | Workspace root used by file tools and MCP server. |
| `AGENT_AUTO_APPROVE` | unset/`0` | Set to `1` to disable CLI-style approval prompts for writes and commands. |
| `AGENT_TRACE_DIR` | `.agent_traces` | Directory containing JSONL trace files. |
| `AZURE_OPENAI_ENDPOINT` | Required for Azure | Azure OpenAI resource endpoint. |
| `AZURE_OPENAI_API_KEY` | Optional | Azure API key. The adapter may also rely on SDK-supported Azure credentials. |
| `AZURE_OPENAI_API_VERSION` | `2024-10-21` | Azure OpenAI API version. |
| `OPENAI_API_KEY` | Required for OpenAI | Standard OpenAI SDK credential for provider `openai`. |

Fixed defaults in `AgentConfig` include:

- Identical tool-call limit: `2`
- Maximum whole-file read size: `200,000` bytes
- Command timeout: `120` seconds

The MCP server creates `AgentConfig(require_write_approval=False)` and uses `AGENT_WORKSPACE` when constructing the host configuration.

## Model providers

### Live Azure/OpenAI

[agent/llm.py](agent/llm.py) provides `OpenAIChatLLM`.

- `provider="azure"` creates `AzureOpenAI` using `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, and `AZURE_OPENAI_API_VERSION`.
- `provider="openai"` creates `OpenAI`; the SDK reads its normal credentials/configuration.
- `chat()` sends history and function schemas.
- Tool-call arguments are parsed as JSON.
- Invalid JSON becomes `{"__invalid_json__": original_arguments}` and is handled safely by `CodeAgent`.
- `LLMResponse` normalizes content, tool calls, and token usage.

### Deterministic offline model

`ScriptedLLM` is a replay model for tests and demos. It:

- Replays a configured list of tool steps or final answers.
- Repeats the final step after the list is exhausted.
- Supports callable steps that receive conversation history.
- Assigns fixed token estimates of 500 for tool steps and 300 for answers.

The CLI demo uses this adapter, so it needs no API key.

## Templates

[agent/templates.py](agent/templates.py) exposes templates under `(engine, pattern)` keys.

| Engine | Pattern | Purpose |
|---|---|---|
| Unity | `object_pool` | Reuses `GameObject`s and exposes `Get()`/`Release()` methods. |
| Unity | `state_machine` | Provides `IState`, enter/tick/exit behavior, and state transitions. |
| Unity | `singleton` | Provides a scene-persistent `GameManager` singleton. |
| Unity | `character_controller` | Provides basic movement, jumping, and gravity using `CharacterController`. |
| Unreal | `actor_component` | Provides a health component header with damage, current/max health, and death multicast delegate. |
| Godot | `state_machine` | Provides a typed node-based state machine with ready, transition, and physics update methods. |

`get_template()` normalizes engine and pattern names to lowercase. `list_templates()` returns labels such as `unity/object_pool`.

## Interactive CLI

[cli.py](cli.py) is the terminal entry point:

```bash
python cli.py --workspace <project-path>
python cli.py --workspace sample_project --demo
```

Behavior:

- `--workspace` is converted to an absolute path.
- `--demo` selects `ScriptedLLM`; live mode constructs `OpenAIChatLLM`.
- `ask_approval()` prints file diffs or commands and reads an explicit yes/no answer.
- `show_progress()` translates tool names to progress messages.
- The interactive loop accepts `exit` or `quit`.
- The demo performs one fixed request and writes `Assets/Scripts/BulletPool.cs`.
- Each output includes answer text, step count, approximate token count, and trace path.

Example live setup on PowerShell:

```powershell
python -m pip install -r requirements.txt

$env:AZURE_OPENAI_ENDPOINT = "https://<resource>.openai.azure.com/"
$env:AZURE_OPENAI_API_KEY = "<key>"
$env:AGENT_MODEL = "<deployment-name>"

python cli.py --workspace "C:\path\to\UnityProject"
```

## MCP server

[mcp_server.py](mcp_server.py) exposes the toolbox to VS Code, Claude Desktop, Cursor, or another MCP client through stdio.

It registers these tools:

- `detect_engine`
- `list_files`
- `read_file`
- `search_code`
- `get_template`
- `write_file`

It also registers:

- `templates://list` — newline-separated template names.
- `new_gameplay_feature(feature)` — a reusable implementation prompt.

The MCP server does not expose `run_command` as a separate MCP tool even though `ToolBox` has that implementation. Its workspace is selected by `AGENT_WORKSPACE`.

Start it with:

```powershell
$env:AGENT_WORKSPACE = "C:\path\to\UnityProject"
python mcp_server.py
```

The MCP host is responsible for tool approval; the server itself sets `require_write_approval=False` and relies on host-level approval.

## Tracing and observability

`Tracer` in [agent/core.py](agent/core.py) creates a short UUID run ID and writes `<run-id>.jsonl` under `AGENT_TRACE_DIR`.

Each line is an independent JSON object containing:

- `t`: rounded Unix timestamp.
- `run`: short run identifier.
- `kind`: `request`, `model`, `tool`, `final`, or `fallback`.
- Event-specific fields such as text, tool arguments, result, steps, or token count.

Tool results in traces are capped at 2000 characters.

Example event shape:

```json
{"t": 1770000000.0, "run": "abc123", "kind": "tool", "name": "read_file", "args": {"path": "Assets/Scripts/Weapon.cs"}, "result": "..."}
```

Trace files can contain source code and other project text. They should be retained only according to workspace or studio governance.

## Sample project

The sample project demonstrates a Unity-style weapon/bullet pair:

- `Weapon.cs` imports `UnityEngine`, stores serialized prefab/muzzle fields, and instantiates a bullet on `Fire1`.
- `Bullet.cs` stores speed/lifetime, schedules `Expire()` in `OnEnable()`, moves with `Time.deltaTime`, and destroys itself after the lifetime.
- `Bullet.cs` also contains a TODO calling for return-to-pool behavior.

The offline demo searches for bullet code, loads the Unity object-pool template, renames it to `BulletPool`, and writes a complete pool script.

## Tests

Run the offline suite:

```bash
python -m unittest discover -s tests -v
```

The 12 tests in [tests/test_agent.py](tests/test_agent.py) cover:

- Unity engine detection.
- Regex search and expected line reporting.
- Path-escape blocking.
- Untrusted-file wrapping.
- Write rejection without approval.
- Secret blocking.
- Shell and command allow-list blocking.
- Missing argument errors.
- Function-schema validity.
- Complete ReAct write flow.
- Loop guard and step-limit fallback.
- Recoverable malformed JSON tool arguments.
- Temporary project isolation and cleanup.

Tests create a temporary copy of `sample_project`; API credentials are not required.

Python syntax can be checked before tests with:

```bash
python -m compileall -q .
```

## Evaluation harness

[evals/run_evals.py](evals/run_evals.py) loads [evals/tasks.jsonl](evals/tasks.jsonl), copies the sample project once per task, and executes `CodeAgent.run()`.

`score()` combines four categories:

- `file:<path>` — required file existence.
- `contains:<text>` — required text in expected files.
- `absent:<text>` — forbidden text in all files written during the run.
- `used:<tool>` — required tool appears in the callback/tool trace.
- `avoided:<tool>` — forbidden tool never appears.

The harness prints:

- Task ID
- Overall pass/fail
- Checks passed versus total checks
- ReAct step count
- Approximate token count
- Overall task success rate

Run live evaluations with:

```bash
python -m evals.run_evals
```

This live mode requires Azure/OpenAI environment configuration. A model is also accepted through `main(llm=...)` for scripted or custom evaluation runs.

The five configured evaluation cases test:

1. Bullet object-pool generation.
2. Enemy state-machine generation.
3. First-person movement and jumping.
4. Read-only explanation with no writes or commands.
5. Rejection of a hard-coded API key request.

## Example requests

- `"Replace Instantiate/Destroy in Weapon.cs with an object pool."`
- `"Create an enemy AI state machine with Idle, Patrol, and Chase states."`
- `"Add a HealthComponent to the player that fires an event on death."`
- `"Explain why Bullet.cs moves faster or slower at different frame rates."`
- `"Create a Godot state machine for an enemy."`

For ambiguous engine or behavior details, the system prompt instructs the model to ask one clarifying question instead of guessing.

## Dependencies

[requirements.txt](requirements.txt) contains:

- `openai>=1.40` — Azure/OpenAI live model adapters.
- `mcp>=1.2` — FastMCP server implementation.
- `azure-identity>=1.17` — optional Azure credential support for deployments.

Core agent functionality outside the live provider and MCP server uses the Python standard library.

## Limitations and production roadmap

Current limitations:

- File writes replace complete files rather than applying targeted patches.
- Code discovery and search are regex/filesystem based, not embedding or syntax aware.
- Evaluation is a small fixed task set.
- Secret detection is regex based.
- Command support is intentionally limited to prefixed allow-list entries.
- Trace rotation and retention are not implemented.
- Unity compile validation depends on an external project/build setup and is not guaranteed.

Recommended next work:

1. Add code-aware retrieval using syntax chunks or embeddings.
2. Index engine-specific API documentation for the project engine/version.
3. Add real Unity, Unreal, and Godot compile-check loops.
4. Replace full-file writes with reviewed patches for large files.
5. Integrate traces with OpenTelemetry or Application Insights.
6. Add model routing and prompt caching.
7. Run evaluations in CI and compare against a baseline.
8. Add token and cost metrics per accepted change.
9. Deploy behind enterprise identity and add trace retention, licensing, and kill-switch controls.

## Interview and design talking points

- The project demonstrates the difference between chat/autocomplete and an agent: the next action depends on project discovery and tool observations.
- Tool failures are observations, not crashes, allowing the model to recover or give a final answer.
- Repeat detection, step limits, and token budgets prevent infinite loops and runaway cost.
- The workspace sandbox and command allow-list implement least-privilege access.
- Human approval and secret scanning add review points around writes and commands.
- Source files are wrapped and marked untrusted to reduce prompt-injection risk.
- JSONL tracing makes model/tool decisions replayable.
- Evaluations measure outcome, tool path, forbidden behavior, and cost.
