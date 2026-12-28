"""Which chat model and embedding model this codebase uses, read from your .env.

Every later week imports from here, so changing provider or model is one line in .env
rather than an edit in ten files. It's yours: change it as your code needs.

Week 1 still asks you to call the provider's own SDK directly as well. This file is
the LangChain side.
"""
from __future__ import annotations

import os

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv(usecwd=True))  # the .env at the root of your repository

PROVIDER = os.getenv("LLM_PROVIDER", "openai").strip().lower()  # openai or anthropic
MODEL = os.getenv("LLM_MODEL") or ("claude-haiku-5-5" if PROVIDER == "anthropic" else "gpt-4o-mini")
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "local").strip().lower()
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")


def chat_model(**kwargs):
    """The LangChain chat model for your provider. Pass extra settings as keyword arguments.

    Read a reply with .text, which works the same for both providers. With either
    provider, max_tokens limits the length of the reply.

    With a Claude model, don't pass temperature: current Claude models reject anything
    but the default. Claude Haiku 5.5 also thinks before it answers unless told not to.
    For Haiku this turns thinking off, so it behaves like gpt-4o-mini: the reply is plain
    text and max_tokens covers only the answer. Larger Claude models reject that setting,
    so they keep thinking on; their .content is then a list of blocks, so use .text.
    """
    if PROVIDER == "anthropic":
        from langchain_anthropic import ChatAnthropic
        if MODEL.startswith("claude-haiku"):
            kwargs.setdefault("thinking", {"type": "disabled"})
        return ChatAnthropic(model=MODEL, **kwargs)
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=MODEL, **kwargs)


def structured(schema, **kwargs):
    """The chat model bound to a Pydantic schema, using the provider's structured output mode."""
    return chat_model(**kwargs).with_structured_output(schema, method="json_schema")


def embeddings():
    """The embedding model. Use the same one to build the index and to embed questions."""
    if EMBEDDING_PROVIDER == "openai":
        from langchain_openai import OpenAIEmbeddings
        return OpenAIEmbeddings(model=EMBEDDING_MODEL)
    from langchain_huggingface import HuggingFaceEmbeddings
    # Runs on your machine. The first call downloads the model, about 135 MB, then it's cached.
    # It reads at most 512 tokens of each chunk and silently ignores the rest, so keep
    # chunk_size at or below about 2,000 characters.
    return HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL, encode_kwargs={"normalize_embeddings": True})
