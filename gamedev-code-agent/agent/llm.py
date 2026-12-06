"""Model adapters. The agent only depends on LLM.chat(), so providers and tests can share one interface."""
# JSON decodes function-call arguments received from a model.
import json
# OS reads provider credentials and Azure endpoint settings from environment variables.
import os


class LLMResponse:
    def __init__(self, content=None, tool_calls=None, tokens=0):
        # Store natural-language content returned by the model.
        self.content = content
        # Normalize missing tool calls to an empty list.
        self.tool_calls = tool_calls or []   # list of {"id", "name", "arguments": dict}
        # Store token usage reported by the provider.
        self.tokens = tokens


class OpenAIChatLLM:
    """Works with Azure OpenAI (default) or OpenAI. Requires `pip install openai`."""

    def __init__(self, model: str, provider: str = "azure", temperature: float = 0.1):
        # Import provider SDK classes lazily so unit tests do not require the package.
        from openai import AzureOpenAI, OpenAI  # imported lazily so tests run without the package
        if provider == "azure":
            # Create the Azure client from endpoint, credential, and API version settings.
            self.client = AzureOpenAI(
                azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
                api_key=os.getenv("AZURE_OPENAI_API_KEY"),   # or use azure-identity / managed identity
                api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
            )
        else:
            # Create a standard OpenAI client; credentials come from OPENAI_API_KEY.
            self.client = OpenAI()
        # Preserve the model/deployment name and sampling temperature.
        self.model, self.temperature = model, temperature

    def chat(self, messages, tools):
        # Send conversation history and function schemas to the provider.
        r = self.client.chat.completions.create(model=self.model, messages=messages, tools=tools,
                                                temperature=self.temperature)
        # Read the first response choice and its assistant message.
        m = r.choices[0].message
        # Convert provider-specific tool calls into the internal common shape.
        calls = []
        for tc in m.tool_calls or []:
            try:
                # Parse arguments; an empty argument string represents an empty object.
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                # Preserve malformed JSON as a marker so the agent can return a useful recovery message.
                args = {"__invalid_json__": tc.function.arguments}
            # Append the normalized call ID, name, and arguments.
            calls.append({"id": tc.id, "name": tc.function.name, "arguments": args})
        # Return the message text, normalized calls, and total token count when available.
        return LLMResponse(m.content, calls, r.usage.total_tokens if r.usage else 0)


class ScriptedLLM:
    """Deterministic fake model for unit tests and offline demos: replays a list of planned steps."""

    def __init__(self, steps):
        # Copy and freeze the replay plan so later list changes cannot alter it accidentally.
        self.steps, self.i = list(steps), 0

    def chat(self, messages, tools):
        # Repeat the last planned step after the plan is exhausted.
        step = self.steps[min(self.i, len(self.steps) - 1)]
        # Advance to the next scripted step.
        self.i += 1
        if callable(step):
            # Allow steps to inspect conversation history dynamically.
            step = step(messages)
        if "tool" in step:
            # Convert a scripted tool step into an internal tool-call response.
            return LLMResponse(None, [{"id": f"call_{self.i}", "name": step["tool"],
                                       "arguments": step.get("args", {})}], tokens=500)
        # Convert a scripted final step into a normal answer response.
        return LLMResponse(step.get("answer", ""), [], tokens=300)
