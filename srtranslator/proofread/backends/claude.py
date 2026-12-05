"""Claude backend, on the Claude API.

anthropic is imported inside the functions that need it, so importing this
module to ask whether credentials exist does not require the optional extra.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from ..models import BackendError, BackendResponse, BackendUnavailable, BackendUsage

LOG = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-sonnet-5-5"
DEFAULT_EFFORT = "medium"

#: Room for a long list of patches plus the thinking Claude bills inside output.
MAX_TOKENS = 32_000

#: A declined review is re-run server-side on the model Anthropic picks for the
#: refusal category. On a model without fallbacks the request runs alone.
FALLBACK_BETA = "server-side-fallback-2026-07-01"


def api_key() -> str | None:
    """CLAUDE_API_KEY first, the name the Stremio add-on's container sets."""
    for name in ("CLAUDE_API_KEY", "ANTHROPIC_API_KEY"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return None


def credentials_available() -> bool:
    return api_key() is not None


def sdk_available() -> bool:
    import importlib.util

    try:
        return importlib.util.find_spec("anthropic") is not None
    except (ImportError, ValueError):
        return False


def default_model() -> str:
    """$SRTRANSLATOR_PROOFREAD_MODEL when it names a Claude model, else Sonnet 5.5.

    The same variable configures the Gemini reviewer, so a Gemini value is skipped.
    """
    configured = os.environ.get("SRTRANSLATOR_PROOFREAD_MODEL", "").strip()
    return configured if configured.startswith("claude-") else DEFAULT_MODEL


def default_thinking_level() -> str:
    return DEFAULT_EFFORT


class ClaudeBackend:
    """One configured reviewing model."""

    name = "claude"

    def __init__(
        self,
        client: Any,
        model: str = DEFAULT_MODEL,
        *,
        effort: str = DEFAULT_EFFORT,
        max_tokens: int = MAX_TOKENS,
    ) -> None:
        self._client = client
        self.model = model
        self.effort = effort
        self.max_tokens = max_tokens

    @classmethod
    def from_env(
        cls, model: str | None = None, *, effort: str | None = None, **kwargs: Any
    ) -> ClaudeBackend:
        """Build a backend from CLAUDE_API_KEY or ANTHROPIC_API_KEY.

        Raises:
            BackendUnavailable: anthropic is not installed, or no key is set.
        """
        try:
            import anthropic
        except ImportError as error:
            raise BackendUnavailable(
                "anthropic is not installed. Install the extra with: "
                'uv tool install "srtranslator[proofread]"'
            ) from error

        key = api_key()
        if not key:
            raise BackendUnavailable(
                "No Claude credentials. Set CLAUDE_API_KEY or ANTHROPIC_API_KEY."
            )
        try:
            client = anthropic.Anthropic(api_key=key)
        except Exception as error:  # noqa: BLE001 - client errors are untyped
            raise BackendUnavailable(f"Could not build a Claude client: {error}") from error

        return cls(
            client, model=model or default_model(), effort=effort or DEFAULT_EFFORT, **kwargs
        )

    def review(
        self,
        system_instruction: str,
        user_content: str,
        *,
        response_schema: Any,
        cached_content: str | None = None,
    ) -> BackendResponse:
        import anthropic

        # No temperature, thinking or tool_choice: Sonnet 5.5 rejects non-default
        # sampling and forced tools, and thinks adaptively when thinking is omitted.
        output_config: dict[str, Any] = {
            "effort": self.effort,
            "format": {
                "type": "json_schema",
                "schema": anthropic.transform_schema(response_schema),
            },
        }
        try:
            with self._client.beta.messages.stream(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system_instruction,
                messages=[{"role": "user", "content": user_content}],
                output_config=output_config,
                betas=[FALLBACK_BETA],
                fallbacks="default",
            ) as stream:
                message = stream.get_final_message()
        except anthropic.APIError as error:
            # The SDK has already retried what retrying can help.
            raise BackendError(f"Claude call failed: {error}") from error
        return self._decode(message)

    def _decode(self, message: Any) -> BackendResponse:
        if message.stop_reason == "refusal":
            details = getattr(message, "stop_details", None)
            category = getattr(details, "category", None)
            raise BackendError(
                f"Claude declined the review (refusal{f', {category}' if category else ''})"
            )
        if message.stop_reason == "max_tokens":
            raise BackendError(f"Claude's answer was cut off at max_tokens={self.max_tokens}")

        # A server-side fallback continues the declined model's partial answer in
        # a new text block, so the answer is every text block in order.
        texts = []
        for block in message.content:
            if block.type == "text":
                texts.append(block.text)
            elif block.type == "fallback":
                LOG.warning(
                    "%s declined the review, %s finished it",
                    getattr(getattr(block, "from_", None), "model", "?"),
                    getattr(getattr(block, "to", None), "model", "?"),
                )
        raw_text = "".join(texts)

        if not raw_text.strip():
            raise BackendError(
                f"Claude returned an empty response (stop_reason={message.stop_reason})"
            )
        try:
            payload = json.loads(raw_text)
        except json.JSONDecodeError as error:
            raise BackendError(f"Claude returned text that is not JSON: {error}") from error

        # Checked as gemini.py checks it: an answer without the field is a failed
        # call, never a clean review that found nothing.
        if not isinstance(payload, dict) or "patches" not in payload:
            raise BackendError(f"Claude returned no 'patches' field: {raw_text.strip()[:200]}")
        patches = payload["patches"]
        if not isinstance(patches, list):
            raise BackendError("Claude returned a 'patches' field that is not a list")

        # message.model is the model that served the answer, a fallback included,
        # so the cost is priced at the rates that were billed.
        return BackendResponse(
            patches=patches,
            usage=self._usage(message),
            model=str(message.model or self.model),
            raw_text=raw_text,
        )

    @staticmethod
    def _usage(message: Any) -> BackendUsage:
        usage = getattr(message, "usage", None)
        if usage is None:
            return BackendUsage()

        def count(field: str) -> int:
            return int(getattr(usage, field, 0) or 0)

        from ..cost import long_prompt_surcharge

        cache_read = count("cache_read_input_tokens")
        # input_tokens counts only the uncached part. Thinking is billed inside
        # output_tokens, so there are no separate thought tokens to add.
        counts = BackendUsage(
            prompt_tokens=count("input_tokens") + cache_read + count("cache_creation_input_tokens"),
            output_tokens=count("output_tokens"),
            thoughts_tokens=0,
            cached_tokens=cache_read,
        )
        # A long prompt is priced per request, so this request's surcharge is added
        # here, where its own counts are still known.
        counts.extra_cost_usd = ClaudeBackend._declined_cost(usage) + long_prompt_surcharge(
            counts, str(getattr(message, "model", "") or "")
        )
        return counts

    @staticmethod
    def _declined_cost(usage: Any) -> float:
        """What the attempts declined before a server-side fallback cost.

        The top-level counts describe only the attempt that answered. When a
        fallback model served the answer, every plain ``message`` iteration before
        it was a declined attempt, priced at the rate of the model that ran it.
        Some declines are not billed; counting them all errs on the high side.
        """
        from ..cost import iteration_cost

        iterations = list(getattr(usage, "iterations", None) or [])
        if not any(getattr(item, "type", "") == "fallback_message" for item in iterations):
            return 0.0
        return sum(
            iteration_cost(item) for item in iterations if getattr(item, "type", "") == "message"
        )

    def create_cached_prefix(
        self, system_instruction: str, prefix_text: str, ttl_seconds: int
    ) -> str | None:
        """Unsupported: each call of a batched review sends the whole transcript."""
        return None

    def delete_cached_prefix(self, name: str) -> None:
        return None
