"""Model adapters. The agent only depends on LLM.chat(), so you can swap providers or use a fake model in tests."""
import json
import os


class LLMResponse:
    def __init__(self, content=None, tool_calls=None, tokens=0):
        self.content = content
        self.tool_calls = tool_calls or []   # list of {"id", "name", "arguments": dict}
        self.tokens = tokens


class OpenAIChatLLM:
    """Works with Azure OpenAI (default) or OpenAI. Requires `pip install openai`."""

    def __init__(self, model: str, provider: str = "azure", temperature: float = 0.1):
        from openai import AzureOpenAI, OpenAI  # imported lazily so tests run without the package
        if provider == "azure":
            self.client = AzureOpenAI(
                azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
                api_key=os.getenv("AZURE_OPENAI_API_KEY"),   # or use azure-identity / managed identity
                api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
            )
        else:
            self.client = OpenAI()
        self.model, self.temperature = model, temperature

    def chat(self, messages, tools):
        r = self.client.chat.completions.create(model=self.model, messages=messages, tools=tools,
                                                temperature=self.temperature)
        m = r.choices[0].message
        calls = []
        for tc in m.tool_calls or []:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {"__invalid_json__": tc.function.arguments}
            calls.append({"id": tc.id, "name": tc.function.name, "arguments": args})
        return LLMResponse(m.content, calls, r.usage.total_tokens if r.usage else 0)


class ScriptedLLM:
    """Deterministic fake model for unit tests and offline demos: replays a list of planned steps."""

    def __init__(self, steps):
        self.steps, self.i = list(steps), 0

    def chat(self, messages, tools):
        step = self.steps[min(self.i, len(self.steps) - 1)]
        self.i += 1
        if callable(step):
            step = step(messages)
        if "tool" in step:
            return LLMResponse(None, [{"id": f"call_{self.i}", "name": step["tool"],
                                       "arguments": step.get("args", {})}], tokens=500)
        return LLMResponse(step.get("answer", ""), [], tokens=300)
