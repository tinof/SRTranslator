"""The Claude proof-reading backend, against a fake client: no network call."""

from types import SimpleNamespace
from typing import Any, Never, Self

import pytest

from srtranslator.proofread.backends import claude
from srtranslator.proofread.models import BackendError, BackendResponse, BackendUnavailable

anthropic = pytest.importorskip("anthropic")
pytest.importorskip("pydantic")

from srtranslator.proofread.schema import response_schema  # noqa: E402


def text(value: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=value)


def message(
    blocks: list[SimpleNamespace],
    *,
    stop_reason: str = "end_turn",
    stop_details: SimpleNamespace | None = None,
    model: str = "claude-sonnet-5-5",
    input_tokens: int = 20_000,
    output_tokens: int = 1_200,
    cache_read: int | None = 3_000,
    cache_creation: int | None = 500,
) -> SimpleNamespace:
    return SimpleNamespace(
        content=blocks,
        stop_reason=stop_reason,
        stop_details=stop_details,
        model=model,
        usage=SimpleNamespace(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_input_tokens=cache_read,
            cache_creation_input_tokens=cache_creation,
        ),
    )


class FakeStream:
    def __init__(self, final: Any) -> None:
        self._final = final

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> bool:
        return False

    def get_final_message(self) -> Any:
        return self._final


class FakeMessages:
    def __init__(self, outcomes: list[Any]) -> None:
        self._outcomes = list(outcomes)
        self.calls = []

    def stream(self, **kwargs: Any) -> FakeStream:
        self.calls.append(kwargs)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return FakeStream(outcome)


class FakeClient:
    def __init__(self, outcomes: list[Any]) -> None:
        self.beta = SimpleNamespace(messages=FakeMessages(outcomes))


def review(backend: claude.ClaudeBackend) -> BackendResponse:
    return backend.review("system", "content", response_schema=response_schema())


@pytest.fixture
def clear_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("CLAUDE_API_KEY", "ANTHROPIC_API_KEY", "SRTRANSLATOR_PROOFREAD_MODEL"):
        monkeypatch.delenv(name, raising=False)


def install_fake_client(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    recorded = {}

    def factory(**kwargs: Any) -> FakeClient:
        recorded.update(kwargs)
        return FakeClient([])

    monkeypatch.setattr(anthropic, "Anthropic", factory)
    return recorded


# --- request ------------------------------------------------------------------


def test_the_request_streams_with_effort_structured_output_and_fallback() -> None:
    client = FakeClient([message([text('{"patches": []}')])])
    backend = claude.ClaudeBackend(client, model="claude-sonnet-5-5", effort="medium")

    review(backend)

    call = client.beta.messages.calls[0]
    assert call["model"] == "claude-sonnet-5-5"
    assert call["max_tokens"] == 32_000
    assert call["system"] == "system"
    assert call["messages"] == [{"role": "user", "content": "content"}]
    assert call["output_config"] == {
        "effort": "medium",
        "format": {
            "type": "json_schema",
            "schema": anthropic.transform_schema(response_schema()),
        },
    }
    assert "patches" in call["output_config"]["format"]["schema"]["properties"]
    assert call["betas"] == ["server-side-fallback-2026-07-01"]
    assert call["fallbacks"] == "default"
    # Sonnet 5.5 rejects non-default sampling and forced tools, and thinking is
    # adaptive by default: none of these may be sent.
    for absent in ("temperature", "top_p", "top_k", "thinking", "tool_choice", "tools"):
        assert absent not in call


def test_usage_counts_cache_reads_and_writes_as_prompt_tokens() -> None:
    client = FakeClient([message([text('{"patches": [{"id": 1}]}')])])
    response = review(claude.ClaudeBackend(client))

    assert response.patches == [{"id": 1}]
    assert response.usage.prompt_tokens == 23_500
    assert response.usage.cached_tokens == 3_000
    assert response.usage.output_tokens == 1_200
    # Claude bills its thinking inside output_tokens.
    assert response.usage.thoughts_tokens == 0
    assert response.model == "claude-sonnet-5-5"


def test_missing_cache_counts_are_zero() -> None:
    client = FakeClient([message([text('{"patches": []}')], cache_read=None, cache_creation=None)])
    response = review(claude.ClaudeBackend(client))
    assert response.usage.prompt_tokens == 20_000
    assert response.usage.cached_tokens == 0


def test_a_fallback_answer_joins_the_text_blocks_and_names_the_serving_model() -> None:
    """A server-side fallback continues the declined model's partial text in a new
    text block, so the answer is every text block in order."""
    fallback = SimpleNamespace(
        type="fallback",
        from_=SimpleNamespace(model="claude-sonnet-5-5"),
        to=SimpleNamespace(model="claude-sonnet-5"),
    )
    client = FakeClient(
        [message([text('{"patches": '), fallback, text("[]}")], model="claude-sonnet-5")]
    )

    response = review(claude.ClaudeBackend(client))

    assert response.patches == []
    assert response.model == "claude-sonnet-5"


# --- failures -----------------------------------------------------------------


def test_a_refusal_is_an_error() -> None:
    details = SimpleNamespace(category="cyber", explanation="declined")
    client = FakeClient([message([text("")], stop_reason="refusal", stop_details=details)])
    with pytest.raises(BackendError) as error:
        review(claude.ClaudeBackend(client))
    assert "declined" in str(error.value)
    assert "cyber" in str(error.value)


def test_a_truncated_answer_is_an_error() -> None:
    client = FakeClient([message([text('{"patches": [')], stop_reason="max_tokens")])
    with pytest.raises(BackendError) as error:
        review(claude.ClaudeBackend(client))
    assert "max_tokens" in str(error.value)


@pytest.mark.parametrize("payload", ["{}", "[]", '{"error": "overloaded"}'])
def test_an_answer_without_patches_is_a_failure(payload: str) -> None:
    with pytest.raises(BackendError) as error:
        review(claude.ClaudeBackend(FakeClient([message([text(payload)])])))
    assert "no 'patches' field" in str(error.value)


def test_text_that_is_not_json_is_an_error() -> None:
    with pytest.raises(BackendError, match="not JSON"):
        review(claude.ClaudeBackend(FakeClient([message([text("patches: none")])])))


def test_an_empty_answer_is_an_error() -> None:
    with pytest.raises(BackendError, match="empty"):
        review(claude.ClaudeBackend(FakeClient([message([])])))


def test_an_api_error_becomes_a_backend_error() -> None:
    import httpx2

    error = anthropic.APIConnectionError(
        request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    )
    with pytest.raises(BackendError, match="Claude call failed"):
        review(claude.ClaudeBackend(FakeClient([error])))


def test_there_is_no_cached_prefix() -> None:
    backend = claude.ClaudeBackend(FakeClient([]))
    assert backend.create_cached_prefix("system", "transcript", 600) is None
    backend.delete_cached_prefix("anything")  # a no-op, never an error


# --- credentials --------------------------------------------------------------


def test_claude_api_key_comes_before_anthropic_api_key(
    monkeypatch: pytest.MonkeyPatch, clear_env: None
) -> None:
    monkeypatch.setenv("CLAUDE_API_KEY", "claude-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-key")
    recorded = install_fake_client(monkeypatch)

    backend = claude.ClaudeBackend.from_env()

    assert recorded["api_key"] == "claude-key"
    assert backend.model == "claude-sonnet-5-5"
    assert backend.effort == "medium"


def test_anthropic_api_key_is_the_fallback(
    monkeypatch: pytest.MonkeyPatch, clear_env: None
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-key")
    recorded = install_fake_client(monkeypatch)

    backend = claude.ClaudeBackend.from_env(model="claude-opus-5-5", effort="high")

    assert recorded["api_key"] == "anthropic-key"
    assert (backend.model, backend.effort) == ("claude-opus-5-5", "high")


def test_no_key_is_unavailable(monkeypatch: pytest.MonkeyPatch, clear_env: None) -> None:
    install_fake_client(monkeypatch)
    assert claude.credentials_available() is False
    with pytest.raises(BackendUnavailable, match="CLAUDE_API_KEY"):
        claude.ClaudeBackend.from_env()


def test_a_client_that_cannot_be_built_is_unavailable(
    monkeypatch: pytest.MonkeyPatch, clear_env: None
) -> None:
    monkeypatch.setenv("CLAUDE_API_KEY", "k")

    def explode(**kwargs: object) -> Never:
        raise RuntimeError("bad proxy settings")

    monkeypatch.setattr(anthropic, "Anthropic", explode)
    with pytest.raises(BackendUnavailable, match="Could not build"):
        claude.ClaudeBackend.from_env()


# --- configured model -----------------------------------------------------------


def test_a_claude_model_in_the_environment_is_the_default(
    monkeypatch: pytest.MonkeyPatch, clear_env: None
) -> None:
    monkeypatch.setenv("CLAUDE_API_KEY", "claude-key")
    monkeypatch.setenv("SRTRANSLATOR_PROOFREAD_MODEL", "claude-opus-5-5")
    install_fake_client(monkeypatch)

    assert claude.default_model() == "claude-opus-5-5"
    assert claude.ClaudeBackend.from_env().model == "claude-opus-5-5"


def test_a_gemini_model_in_the_environment_is_not_a_claude_default(
    monkeypatch: pytest.MonkeyPatch, clear_env: None
) -> None:
    """The same variable names the Gemini reviewer, so a Gemini value never reaches
    the Claude API."""
    monkeypatch.setenv("SRTRANSLATOR_PROOFREAD_MODEL", "gemini-3.8-flash")
    assert claude.default_model() == "claude-sonnet-5-5"


# --- declined attempts ------------------------------------------------------------


def iteration(kind: str, model: str, *, input_tokens: int, output_tokens: int) -> SimpleNamespace:
    return SimpleNamespace(
        type=kind,
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_input_tokens=0,
        cache_creation_input_tokens=0,
    )


def test_a_declined_attempt_before_a_fallback_is_charged_at_its_own_rate() -> None:
    served = message(
        [text('{"patches": []}')], model="claude-sonnet-5", cache_read=0, cache_creation=0
    )
    served.usage.iterations = [
        iteration("message", "claude-sonnet-5-5", input_tokens=20_000, output_tokens=1_000),
        iteration("fallback_message", "claude-sonnet-5", input_tokens=20_000, output_tokens=1_200),
    ]

    response = review(claude.ClaudeBackend(FakeClient([served])))

    # Sonnet 5.5 at $2 in and $10 out per million: 0.04 + 0.01.
    assert response.usage.extra_cost_usd == pytest.approx(0.05)
    assert response.usage.prompt_tokens == 20_000


def test_an_answer_without_a_fallback_has_no_extra_cost() -> None:
    plain = message([text('{"patches": []}')])
    plain.usage.iterations = [
        iteration("message", "claude-sonnet-5-5", input_tokens=20_000, output_tokens=1_200),
    ]
    assert review(claude.ClaudeBackend(FakeClient([plain]))).usage.extra_cost_usd == 0.0


def test_one_long_haiku_request_carries_its_surcharge() -> None:
    long = message(
        [text('{"patches": []}')],
        model="claude-haiku-5-5",
        input_tokens=120_000,
        output_tokens=14_000,
        cache_read=0,
        cache_creation=0,
    )
    response = review(claude.ClaudeBackend(FakeClient([long]), model="claude-haiku-5-5"))

    from srtranslator.proofread import cost

    assert cost.compute_cost(response.usage, "claude-haiku-5-5") == pytest.approx(0.095)
