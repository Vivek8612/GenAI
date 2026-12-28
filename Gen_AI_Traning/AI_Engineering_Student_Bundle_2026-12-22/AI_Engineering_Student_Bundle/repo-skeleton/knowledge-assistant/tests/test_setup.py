"""Runs without a key or a network: it checks your .env is found and its settings load.

    uv run python -m pytest        # from inside this codebase folder
"""
import os

from dotenv import find_dotenv

from app import llm


def test_env_file_found():
    assert find_dotenv(usecwd=True), "no .env found: copy .env.example to .env at the root of your repository"


def test_settings_load():
    assert llm.PROVIDER in ("openai", "anthropic"), "set LLM_PROVIDER to openai or anthropic in .env"
    assert os.getenv("LLM_MODEL"), "set LLM_MODEL in .env"
    assert llm.EMBEDDING_PROVIDER in ("local", "openai")
