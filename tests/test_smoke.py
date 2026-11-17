"""Milestone 1 smoke tests: the package imports and config loads correctly."""

import pytest

import rag
from rag.config import load_config


def test_package_imports():
    assert rag.__name__ == "rag"


def test_config_has_expected_sections():
    config = load_config()
    for section in ["llm", "embeddings", "chunking", "retrieval", "paths"]:
        assert section in config
    assert config["chunking"]["chunk_size"] > config["chunking"]["chunk_overlap"]


def test_env_var_overrides_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "Anthropic")
    assert load_config()["llm"]["provider"] == "anthropic"


def test_invalid_provider_raises(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "not-a-provider")
    with pytest.raises(ValueError):
        load_config()
