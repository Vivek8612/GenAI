"""Retired on 25 November 2026. There is no course gateway: you use your own OpenAI or
Claude key. This file only runs check_models.py, which replaced it.

    uv run python check_models.py
"""
import pathlib, runpy

print("check_gateway.py is retired, because there is no course gateway. Running check_models.py.\n")
runpy.run_path(str(pathlib.Path(__file__).with_name("check_models.py")), run_name="__main__")
