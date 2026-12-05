"""What a proof-reading run is about to cost, and what it did cost.

The estimate exists so a mistake in a script cannot quietly spend money, and the
measured figure exists so the estimate can be checked against reality.
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import BackendUsage

#: USD per million tokens: (input, output, cached input). Output includes the
#: thinking tokens a reasoning model bills.
#:
#: The Gemini rates were verified against Google's published rates in September
#: 2026. The Flash rates are introductory and are scheduled to double on 1 January
#: 2027, so treat a Gemini cost printed after that date as a floor, not a quote.
PRICES: dict[str, tuple[float, float, float]] = {
    "gemini-3.8-flash": (0.75, 3.75, 0.075),
    "gemini-3.7-flash": (0.75, 3.75, 0.075),
    "gemini-3.6-flash": (0.75, 3.75, 0.075),
    "gemini-3.5-flash-lite": (0.30, 2.50, 0.03),
    "gemini-3-flash": (0.50, 3.00, 0.05),
    "gemini-3-flash-lite": (0.25, 1.50, 0.025),
    # Claude API list prices with global routing, as the Stremio add-on's cost
    # table read them on 2026-11-29. Thinking is billed as output. Opus 5, Opus 4.8
    # and Sonnet 5 are here because a server-side refusal fallback can serve the
    # answer on one of them, and the reply names the model that served it. Haiku
    # 5.5 bills a prompt over 100K tokens at five times its rates.
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
    "claude-opus-5": (5.00, 25.00, 0.50),
    "claude-opus-4-8": (5.00, 25.00, 0.50),
    "claude-sonnet-5": (2.00, 10.00, 0.20),
}

#: Models that bill a long prompt at a multiple of their rates: (prompt tokens
#: above which a request is long, multiplier for all of its tokens).
LONG_PROMPT: dict[str, tuple[int, float]] = {
    "claude-haiku-5-5": (100_000, 5.0),
}

PRICES_VALID_UNTIL = "2026-12-31"

#: Characters per token. Finnish packs fewer characters into a token than English
#: does, so the two languages are counted separately.
_CHARS_PER_TOKEN: dict[str, float] = {"fi": 3.2, "et": 3.2, "hu": 3.2}
_DEFAULT_CHARS_PER_TOKEN = 4.0

#: What to assume the model will write back before it has written anything: a
#: few patches plus the thinking tokens a medium reasoning level spends.
ASSUMED_OUTPUT_TOKENS = 4_000
ASSUMED_THINKING_TOKENS = 10_000


@dataclass
class CostEstimate:
    prompt_tokens: int
    output_tokens: int
    cost_usd: float | None

    def to_dict(self) -> dict[str, object]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "output_tokens": self.output_tokens,
            "cost_usd": None if self.cost_usd is None else round(self.cost_usd, 4),
        }


def normalize_model(model: str) -> str:
    model = (model or "").strip()
    if model.startswith("models/"):
        model = model.split("/", 1)[1]
    return model.split("@")[0]


def estimate_tokens(text: str, lang: str = "") -> int:
    """Rough token count for a block of text, without calling the API."""
    base = (lang or "").strip().lower().split("-")[0]
    divisor = _CHARS_PER_TOKEN.get(base, _DEFAULT_CHARS_PER_TOKEN)
    return int(len(text) / divisor) + 1


def estimate(
    prompt_text: str,
    model: str,
    *,
    source_lang: str = "",
    calls: int = 1,
) -> CostEstimate:
    """Cost of a run that has not happened yet.

    The prompt is mixed source and target text, so it is counted at the denser of
    the two rates. Over-counting here is the safe direction: it can only make the
    guard fire early, never late.
    """
    prompt_tokens = estimate_tokens(prompt_text, source_lang or "fi") * max(calls, 1)
    output_tokens = (ASSUMED_OUTPUT_TOKENS + ASSUMED_THINKING_TOKENS) * max(calls, 1)

    prices = PRICES.get(normalize_model(model))
    if prices is None:
        return CostEstimate(prompt_tokens, output_tokens, None)

    input_price, output_price, _ = prices
    cost = (prompt_tokens * input_price + output_tokens * output_price) / 1_000_000
    cost *= _long_prompt_factor(model, prompt_tokens // max(calls, 1))
    return CostEstimate(prompt_tokens, output_tokens, cost)


def _long_prompt_factor(model: str, prompt_tokens: int) -> float:
    threshold, factor = LONG_PROMPT.get(normalize_model(model), (0, 1.0))
    return factor if threshold and prompt_tokens > threshold else 1.0


def iteration_cost(item: object) -> float:
    """Cost of one Claude usage iteration, priced at the model that ran it."""

    def count(field: str) -> int:
        return int(getattr(item, field, 0) or 0)

    cache_read = count("cache_read_input_tokens")
    usage = BackendUsage(
        prompt_tokens=count("input_tokens") + cache_read + count("cache_creation_input_tokens"),
        output_tokens=count("output_tokens"),
        cached_tokens=cache_read,
    )
    model = str(getattr(item, "model", "") or "")
    return (compute_cost(usage, model) or 0.0) + long_prompt_surcharge(usage, model)


def compute_cost(usage: BackendUsage, model: str) -> float | None:
    """Cost of a run that has happened, from the provider's own token counts.

    The counts are summed over the run's requests, so they are priced at the base
    rates; a backend adds a long request's surcharge to ``extra_cost_usd`` itself.
    """
    cost = _base_cost(usage, model)
    return None if cost is None else cost + usage.extra_cost_usd


def long_prompt_surcharge(usage: BackendUsage, model: str) -> float:
    """What one request costs above its base rates when its prompt counts as long."""
    factor = _long_prompt_factor(model, usage.prompt_tokens)
    base = _base_cost(usage, model)
    return 0.0 if factor == 1.0 or base is None else base * (factor - 1.0)


def _base_cost(usage: BackendUsage, model: str) -> float | None:
    prices = PRICES.get(normalize_model(model))
    if prices is None:
        return None

    input_price, output_price, cached_price = prices
    fresh_prompt = max(usage.prompt_tokens - usage.cached_tokens, 0)
    billed_output = usage.output_tokens + usage.thoughts_tokens

    cost = (
        fresh_prompt * input_price
        + usage.cached_tokens * cached_price
        + billed_output * output_price
    ) / 1_000_000
    return cost
