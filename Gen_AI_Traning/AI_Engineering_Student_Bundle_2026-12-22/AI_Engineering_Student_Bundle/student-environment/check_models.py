"""Check that your API key reaches every model the course uses. Run it on day 1.

    uv run python check_models.py

It reads your settings from a .env file in the folder you run it from (or any folder
above it), or from your environment. Copy .env.example to .env and fill in one key.

Five small calls, well under a cent in total, plus a one-off download of the
embedding model, about 135 MB:

    chat        LLM_MODEL         weeks 1 to 10
    structured  LLM_MODEL         week 1's structured output
    tools       LLM_MODEL         weeks 4 to 10, tool calling
    vision      LLM_MODEL         week 3's OCR route, and the capstone
    embeddings  EMBEDDING_MODEL   weeks 2 to 10, on your own machine

Every FAIL line says what is wrong and what to do about it. If a FAIL line asks you
to, post it in the channel. Your key is never printed.
"""
from __future__ import annotations

import base64, os, struct, sys, time, zlib

from pydantic import BaseModel

DEFAULT_MODEL = {"openai": "gpt-4o-mini", "anthropic": "claude-haiku-5-5"}
KEY_VAR = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}
GATEWAY_NAMES = {"course-model", "course-embeddings"}


class Colour(BaseModel):
    colour: str
    count: int


ORDER_TOOL = {
    "name": "get_order_status",
    "description": "Look up the status of a customer order by its order id.",
    "schema": {"type": "object", "properties": {"order_id": {"type": "string"}},
               "required": ["order_id"], "additionalProperties": False},
}


def env(name: str) -> str:
    return (os.environ.get(name) or "").strip()


SETTING_VARS = ("LLM_PROVIDER", "LLM_MODEL", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_BASE_URL",
                "ANTHROPIC_BASE_URL", "EMBEDDING_PROVIDER", "EMBEDDING_MODEL")


def load_dotenv_file() -> tuple[str, list[str]]:
    """Load .env. Returns its path, and the settings your shell overrides it with."""
    try:
        from dotenv import dotenv_values, find_dotenv, load_dotenv
    except ImportError:
        return "", []
    path = find_dotenv(usecwd=True)
    shadowed = []
    if path:
        in_file = dotenv_values(path)
        shadowed = [v for v in SETTING_VARS
                    if env(v) and (in_file.get(v) or "").strip() and env(v) != in_file[v].strip()]
        load_dotenv(path, override=False)  # anything already set in your shell wins
    return path, shadowed


def tiny_png(rgb=(200, 30, 30), size=16) -> str:
    """A solid red square as base64 PNG, built without any imaging library."""
    raw = b"".join(b"\x00" + bytes(rgb) * size for _ in range(size))
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    return base64.b64encode(png).decode()


def settings() -> tuple[dict, list[str], list[str]]:
    """Work out what the participant asked for, and what is wrong with it before any call."""
    s, fatal, notes = {}, [], []
    model = env("LLM_MODEL")
    provider = env("LLM_PROVIDER").lower()
    if not provider:
        if model.startswith("claude"):
            provider = "anthropic"
        elif not env("OPENAI_API_KEY") and env("ANTHROPIC_API_KEY"):
            provider = "anthropic"
        else:
            provider = "openai"
        notes.append(f"LLM_PROVIDER isn't set, so this assumes {provider}. Set it in .env to be sure.")
    if provider not in KEY_VAR:
        fatal.append(f"LLM_PROVIDER is {provider!r}. Set it to openai or anthropic.")
        provider = "openai"
    if not model:
        model = DEFAULT_MODEL[provider]
        notes.append(f"LLM_MODEL isn't set, so this uses the course default, {model}. Set it in .env.")
    s["provider"], s["model"] = provider, model

    mismatch = False
    if model in GATEWAY_NAMES:
        fatal.append(f"LLM_MODEL is {model!r}, a name from the cancelled course gateway. Set "
                     f"LLM_MODEL=gpt-4o-mini for an OpenAI key, or claude-haiku-5-5 for a Claude key.")
    elif provider == "openai" and model.startswith("claude"):
        mismatch = True
        if env("OPENAI_API_KEY") and not env("ANTHROPIC_API_KEY"):
            fatal.append("LLM_MODEL is a Claude model, but your key is an OpenAI key. Set LLM_MODEL=gpt-4o-mini.")
        else:
            fatal.append("LLM_MODEL is a Claude model but LLM_PROVIDER is openai. With a Claude key, set "
                         "LLM_PROVIDER=anthropic. With an OpenAI key, set LLM_MODEL=gpt-4o-mini.")
    elif provider == "anthropic" and not model.startswith("claude"):
        mismatch = True
        if env("OPENAI_API_KEY") and not env("ANTHROPIC_API_KEY"):
            fatal.append(f"LLM_PROVIDER is anthropic, but your key is an OpenAI key and LLM_MODEL is {model!r}. "
                         f"Set LLM_PROVIDER=openai.")
        else:
            fatal.append(f"LLM_PROVIDER is anthropic but LLM_MODEL is {model!r}. Set LLM_MODEL=claude-haiku-5-5.")

    key_var = KEY_VAR[provider]
    key = env(key_var)
    other = "anthropic" if provider == "openai" else "openai"
    if not key and mismatch:
        pass  # the line above already says what to change
    elif not key and env(KEY_VAR[other]):
        fatal.append(f"{KEY_VAR[other]} is set but LLM_PROVIDER is {provider}. With "
                     f"{'a Claude' if other == 'anthropic' else 'an OpenAI'} key, set LLM_PROVIDER={other} "
                     f"and LLM_MODEL={DEFAULT_MODEL[other]}.")
    elif not key:
        if env("LLM_API_KEY"):
            fatal.append(f"Your key is in LLM_API_KEY, which nothing in the course reads. Rename it to "
                         f"{key_var}: the {'OpenAI' if provider == 'openai' else 'Anthropic'} SDK, LangChain "
                         f"and DeepEval all read that name.")
        else:
            where = ("the key from your own account at platform.openai.com" if provider == "openai"
                     else "your Claude Console API key, which starts sk-ant-,")
            fatal.append(f"{key_var} isn't set. Put {where} in .env.")
    elif provider == "openai" and key.startswith("sk-ant-"):
        fatal.append("OPENAI_API_KEY holds a Claude key (it starts sk-ant-). Put it in ANTHROPIC_API_KEY "
                     "and set LLM_PROVIDER=anthropic, or use an OpenAI key here.")
    elif provider == "anthropic" and not key.startswith("sk-ant-"):
        fatal.append("ANTHROPIC_API_KEY doesn't start sk-ant-, so it isn't a Claude Console API key. A "
                     "claude.ai or Claude Code login is not an API key.")
    s["key_var"] = key_var

    for var, default in (("OPENAI_BASE_URL", "https://api.openai.com/v1"),
                         ("ANTHROPIC_BASE_URL", "https://api.anthropic.com")):
        url = env(var).rstrip("/")
        if url and url != default:
            notes.append(f"{var} is set to {url}, so requests go there instead of to the provider. If that "
                         f"is the old gateway address, delete {var}.")
    if env("LLM_BASE_URL"):
        notes.append("LLM_BASE_URL is set. Nothing in the course reads it, so you can delete it.")

    emb_provider = (env("EMBEDDING_PROVIDER") or "local").lower()
    emb_model = env("EMBEDDING_MODEL") or "BAAI/bge-small-en-v1.5"
    if emb_model in GATEWAY_NAMES:
        fatal.append(f"EMBEDDING_MODEL is {emb_model!r}, the cancelled gateway's name. Set "
                     f"EMBEDDING_PROVIDER=local and EMBEDDING_MODEL=BAAI/bge-small-en-v1.5.")
    elif emb_provider not in ("local", "openai"):
        fatal.append(f"EMBEDDING_PROVIDER is {emb_provider!r}. Set it to local.")
    elif emb_provider == "openai" and not emb_model.startswith("text-embedding-"):
        fatal.append(f"EMBEDDING_PROVIDER is openai but {emb_model} isn't an OpenAI model: it runs on your "
                     f"own machine. Set EMBEDDING_PROVIDER=local.")
    elif emb_provider == "local" and emb_model.startswith("text-embedding-"):
        fatal.append(f"{emb_model} is an OpenAI model, so it can't run locally. Set "
                     f"EMBEDDING_MODEL=BAAI/bge-small-en-v1.5, or EMBEDDING_PROVIDER=openai if you already "
                     f"built an index with it.")
    elif emb_provider == "openai" and not env("OPENAI_API_KEY"):
        fatal.append("EMBEDDING_PROVIDER is openai, which needs OPENAI_API_KEY. Claude has no embedding "
                     "model, so set EMBEDDING_PROVIDER=local.")
    s["emb_provider"], s["emb_model"] = emb_provider, emb_model
    return s, fatal, notes


def provider_message(e: Exception) -> str:
    """The provider's own error message, without the SDK's wrapping."""
    body = getattr(e, "body", None)
    if isinstance(body, dict):
        inner = body.get("error", body)
        if isinstance(inner, dict) and inner.get("message"):
            return str(inner["message"])
    return str(getattr(e, "message", None) or e)


def explain(e: Exception, s: dict) -> str:
    """Turn an exception into one line a participant can act on."""
    name = type(e).__name__
    msg = provider_message(e).replace("\n", " ")
    status = getattr(e, "status_code", None)
    if "Connection" in name or "Timeout" in name:
        return (f"can't reach the {s['provider']} API ({name}). Check your network or proxy, and that "
                f"OPENAI_BASE_URL or ANTHROPIC_BASE_URL isn't pointing at an old address.")
    if status == 401:
        return (f"your key was rejected. Check {s['key_var']} holds the whole key, with no quotes or "
                f"spaces, and that it hasn't been revoked. ({msg[:240]})")
    if status == 403:
        return (f"your key isn't allowed to do this. Check the key's permissions and the project's "
                f"allowed models in your account. ({msg[:160]})")
    if status == 404:
        return (f"{s['model']} doesn't exist or your project can't use it. Check LLM_MODEL, and that "
                f"your project allows this model in your account's settings. ({msg[:120]})")
    if status == 429:
        if "quota" in msg.lower() or "billing" in msg.lower():
            return (f"your account is out of credit or over its spending limit. Check billing in your "
                    f"account; it isn't your code. ({msg[:120]})")
        return (f"rate limit. Wait a minute and run this once more. "
                f"Don't put it in a loop. ({msg[:120]})")
    if status == 400 and "credit balance" in msg.lower():
        return f"your Claude account has no credit. Check billing in the Claude Console. ({msg[:120]})"
    if status is not None:
        return f"HTTP {status}: {msg[:200]}"
    if isinstance(e, OSError) and "huggingface" in msg.lower():
        return ("couldn't download the embedding model from huggingface.co. If you're on a corporate "
                "network or VPN, try another network once; the model is cached after that. Post this "
                f"line if it still fails. ({msg[:120]})")
    return f"{name}: {msg[:200]}"


def openai_checks(model: str) -> list[tuple[str, callable]]:
    from openai import OpenAI
    client = OpenAI(max_retries=1, timeout=60)

    def text(r):
        return (r.choices[0].message.content or "").strip()

    def chat():
        r = client.chat.completions.create(model=model, max_completion_tokens=200, messages=[
            {"role": "user", "content": "Reply with the word OK."}])
        if not text(r):
            raise RuntimeError("the model replied with nothing")
        return f"replied {text(r)[:20]!r}"

    def structured():
        r = client.chat.completions.parse(model=model, max_completion_tokens=200, response_format=Colour,
                                          messages=[{"role": "user", "content": "The colour is red and the count is 3."}])
        p = r.choices[0].message.parsed
        if p is None or p.count != 3:
            raise RuntimeError(f"structured output didn't validate: {p!r}")
        return f"returned {p.model_dump()}"

    def tools():
        r = client.chat.completions.create(model=model, max_completion_tokens=200, messages=[
            {"role": "user", "content": "What is the status of order 12345?"}],
            tools=[{"type": "function", "function": {"name": ORDER_TOOL["name"],
                    "description": ORDER_TOOL["description"], "parameters": ORDER_TOOL["schema"]}}])
        calls = r.choices[0].message.tool_calls or []
        if not calls or calls[0].function.name != ORDER_TOOL["name"]:
            raise RuntimeError(f"expected a call to {ORDER_TOOL['name']}, got {text(r)[:60]!r}")
        return f"called {calls[0].function.name}({calls[0].function.arguments})"

    def vision():
        r = client.chat.completions.create(model=model, max_completion_tokens=200, messages=[{"role": "user", "content": [
            {"type": "text", "text": "What colour is this square? One word."},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + tiny_png(), "detail": "low"}}]}])
        return saw_red(text(r))

    return [("chat", chat), ("structured", structured), ("tools", tools), ("vision", vision)]


def anthropic_omit():
    from anthropic import omit
    return omit


def saw_red(reply: str) -> str:
    if "red" not in reply.lower():
        raise RuntimeError(f"the reply was {reply[:40]!r}, not the square's colour (red), so the image "
                           f"may not have reached the model")
    return f"saw {reply[:20]!r}"


# Claude Haiku 5.5 thinks before answering unless told not to. The course turns it off
# for Haiku (app/llm.py does the same), so replies are plain text, as with gpt-4o-mini.
# Larger Claude models reject {"type": "disabled"}, so they keep the default.
def anthropic_checks(model: str) -> list[tuple[str, callable]]:
    from anthropic import Anthropic
    client = Anthropic(max_retries=1, timeout=60)
    NO_THINKING = {"type": "disabled"} if model.startswith("claude-haiku") else anthropic_omit()

    def text(r):
        return "".join(b.text for b in r.content if b.type == "text").strip()

    def chat():
        r = client.messages.create(model=model, max_tokens=1024, thinking=NO_THINKING, messages=[
            {"role": "user", "content": "Reply with the word OK."}])
        if not text(r):
            raise RuntimeError(f"the model replied with nothing (stop_reason={r.stop_reason})")
        return f"replied {text(r)[:20]!r}"

    def structured():
        r = client.messages.parse(model=model, max_tokens=1024, thinking=NO_THINKING, output_format=Colour, messages=[
            {"role": "user", "content": "The colour is red and the count is 3."}])
        p = r.parsed_output
        if p is None or p.count != 3:
            raise RuntimeError(f"structured output didn't validate: {p!r}")
        return f"returned {p.model_dump()}"

    def tools():
        r = client.messages.create(model=model, max_tokens=1024, thinking=NO_THINKING, messages=[
            {"role": "user", "content": "What is the status of order 12345?"}],
            tools=[{"name": ORDER_TOOL["name"], "description": ORDER_TOOL["description"],
                    "input_schema": ORDER_TOOL["schema"]}])
        uses = [b for b in r.content if b.type == "tool_use"]
        if not uses or uses[0].name != ORDER_TOOL["name"]:
            raise RuntimeError(f"expected a call to {ORDER_TOOL['name']}, got {text(r)[:60]!r}")
        return f"called {uses[0].name}({uses[0].input})"

    def vision():
        r = client.messages.create(model=model, max_tokens=1024, thinking=NO_THINKING, messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": tiny_png()}},
            {"type": "text", "text": "What colour is this square? One word."}]}])
        return saw_red(text(r))

    return [("chat", chat), ("structured", structured), ("tools", tools), ("vision", vision)]


def embedding_check(provider: str, model: str):
    def local():
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        from langchain_huggingface import HuggingFaceEmbeddings
        t = time.time()
        emb = HuggingFaceEmbeddings(model_name=model, encode_kwargs={"normalize_embeddings": True})
        v = emb.embed_query("returns window")
        return f"{len(v)} dimensions, on this machine, {time.time() - t:.0f}s"

    def remote():
        from openai import OpenAI
        r = OpenAI(max_retries=1, timeout=60).embeddings.create(model=model, input="returns window")
        return f"{len(r.data[0].embedding)} dimensions, through your OpenAI key"

    return local if provider == "local" else remote


def main() -> int:
    dotenv_path, shadowed = load_dotenv_file()
    s, fatal, notes = settings()
    for v in shadowed:
        notes.insert(0, f"{v} is also set in your shell, and the shell's value wins over .env. If it's left "
                        f"over from an old setup, unset it or close this terminal and open a new one.")
    print(f"Settings from: {dotenv_path or 'your environment (no .env file found)'}")
    print(f"Provider:      {s['provider']}, key in {s['key_var']} ({'set' if env(s['key_var']) else 'NOT SET'})")
    print(f"Chat model:    {s['model']}")
    print(f"Embeddings:    {s['emb_model']} ({s['emb_provider']})\n")
    for n in notes:
        print(f"NOTE  {n}")
    if fatal:
        for f in fatal:
            print(f"FAIL  setup       {f}")
        print(f"\nFix the setup line{'s' if len(fatal) > 1 else ''} above, then run this again. No calls were made.")
        return 2
    if notes:
        print()

    checks = openai_checks(s["model"]) if s["provider"] == "openai" else anthropic_checks(s["model"])
    checks.append(("embeddings", embedding_check(s["emb_provider"], s["emb_model"])))
    results = []
    chat_failed = False
    for label, fn in checks:
        shown = s["emb_model"] if label == "embeddings" else s["model"]
        if chat_failed and label != "embeddings":
            # Same key, same model: once chat fails, the next three fail the same way.
            results.append(False)
            print(f"SKIP  {label:<11} {shown:<24} not tried, because chat failed. Fix that first.")
            continue
        try:
            detail = fn()
            results.append(True)
            print(f"PASS  {label:<11} {shown:<24} {detail}")
        except Exception as e:  # report every failure, then carry on to the next check
            results.append(False)
            chat_failed = chat_failed or label == "chat"
            print(f"FAIL  {label:<11} {shown:<24} {explain(e, s)}")
    if all(results):
        print(f"\nALL {len(results)} CHECKS PASSED. Your key reaches every model the course uses.")
        return 0
    print(f"\n{results.count(False)} of {len(results)} failed. If a FAIL line says to, post it in the channel.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
