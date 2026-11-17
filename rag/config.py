"""Load project settings from config.yaml, with environment-variable overrides.

Order of precedence (highest wins):
  1. Environment variables (including ones loaded from .env)
  2. config.yaml

Secrets (API keys) are only ever read from the environment, never from config.yaml.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.yaml"

VALID_PROVIDERS = {"anthropic", "openai", "ollama"}


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    """Read config.yaml and apply env-var overrides. Returns a plain dict."""
    load_dotenv(PROJECT_ROOT / ".env")  # no-op if .env doesn't exist

    with open(path, encoding="utf-8") as f:
        config = yaml.safe_load(f)

    provider = os.getenv("LLM_PROVIDER")
    if provider:
        config["llm"]["provider"] = provider.strip().lower()

    if config["llm"]["provider"] not in VALID_PROVIDERS:
        raise ValueError(
            f"Unknown LLM provider {config['llm']['provider']!r}. "
            f"Choose one of: {sorted(VALID_PROVIDERS)}"
        )
    return config


def get_api_key(provider: str) -> str | None:
    """Return the API key for a provider from the environment (None for Ollama)."""
    env_names = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}
    name = env_names.get(provider)
    return os.getenv(name) if name else None
