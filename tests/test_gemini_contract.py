"""Contract tests against the installed google-genai library (no network calls).

The backend tests replace genai.Client with a fake, so these check that every call and
field GeminiBackend uses still exists in the SDK the lock installs (3.x), and that
the add-on image runs (3.x).
"""

import inspect
from collections.abc import Callable
from typing import Any

import pytest

pytest.importorskip("google.genai")

from google import genai
from google.genai import caches, models, types

from srtranslator.proofread.backends.gemini import GeminiBackend


def keyword_names(func: Callable[..., Any]) -> set[str]:
    return {
        name
        for name, param in inspect.signature(func).parameters.items()
        if param.kind in (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
    }


def test_client_accepts_the_keywords_from_env_passes() -> None:
    assert {"api_key", "vertexai", "project", "location"} <= keyword_names(genai.Client.__init__)


def test_generate_content_accepts_the_keywords_call_passes() -> None:
    assert {"model", "contents", "config"} <= keyword_names(models.Models.generate_content)


def test_cache_calls_accept_the_keywords_the_backend_passes() -> None:
    assert {"model", "config"} <= keyword_names(caches.Caches.create)
    assert "name" in keyword_names(caches.Caches.delete)


def test_usage_metadata_has_the_fields_usage_reads() -> None:
    # _usage reads these with getattr(..., 0), so a rename would report zero cost.
    fields = set(types.GenerateContentResponseUsageMetadata.model_fields)
    assert {
        "prompt_token_count",
        "candidates_token_count",
        "thoughts_token_count",
        "cached_content_token_count",
    } <= fields


def test_response_has_the_fields_decode_reads() -> None:
    assert {"parsed", "candidates", "usage_metadata"} <= set(
        types.GenerateContentResponse.model_fields
    )
    assert hasattr(types.GenerateContentResponse, "text")
    assert "finish_reason" in types.Candidate.model_fields


def test_usage_reads_a_real_usage_metadata_object() -> None:
    response = types.GenerateContentResponse(
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=100,
            candidates_token_count=20,
            thoughts_token_count=5,
            cached_content_token_count=60,
        )
    )
    usage = GeminiBackend._usage(response)
    assert (usage.prompt_tokens, usage.output_tokens) == (100, 20)
    assert (usage.thoughts_tokens, usage.cached_tokens) == (5, 60)


class RecordingCaches:
    def __init__(self) -> None:
        self.created = None
        self.deleted = None

    def create(self, *, model: str, config: types.CreateCachedContentConfig) -> types.CachedContent:
        self.created = (model, config)
        return types.CachedContent(name="cachedContents/abc")

    def delete(self, *, name: str) -> None:
        self.deleted = name


class RecordingClient:
    def __init__(self) -> None:
        self.caches = RecordingCaches()


def test_cached_prefix_builds_a_real_cache_config() -> None:
    client = RecordingClient()
    backend = GeminiBackend(client, model="gemini-test")

    name = backend.create_cached_prefix("system text", "prefix text", 600)
    backend.delete_cached_prefix("cachedContents/abc")

    assert name == "cachedContents/abc"
    assert client.caches.created is not None
    model, config = client.caches.created
    assert model == "gemini-test"
    assert isinstance(config, types.CreateCachedContentConfig)
    assert config.system_instruction == "system text"
    assert config.contents == ["prefix text"]
    assert config.ttl == "600s"
    assert client.caches.deleted == "cachedContents/abc"
