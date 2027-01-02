"""Contract tests against the installed deepl library (no network calls)."""

import inspect

import deepl

from srtranslator.translators.deepl_api import DeeplApi


def test_request_kwargs_match_deepl_translate_text_signature() -> None:
    translator = DeeplApi(
        "test-key",
        context="Global context",
        model_type="quality_optimized",
        preserve_formatting=True,
        tag_handling="xml",
        tag_handling_version="v2",
        split_sentences="nonewlines",
        custom_instructions=["Keep character names untranslated"],
        glossary_id="glossary-123",
        style_rule="style-rule-123",
        translation_memory="tm-123",
        translation_memory_threshold=80,
    )

    kwargs = translator._request_kwargs("EN", "FI", context="Chunk context")
    sig = inspect.signature(deepl.DeepLClient.translate_text)
    accepted = {
        name
        for name, param in sig.parameters.items()
        if param.kind
        in (
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.KEYWORD_ONLY,
        )
        and name not in {"self", "text"}
    }

    expected_optional = {
        "context",
        "preserve_formatting",
        "tag_handling",
        "tag_handling_version",
        "split_sentences",
        "custom_instructions",
        "glossary",
        "style_rule",
        "translation_memory",
        "translation_memory_threshold",
    }
    unknown = set(kwargs) - accepted
    assert not unknown, f"DeeplApi._request_kwargs produced unknown keys: {sorted(unknown)}"
    missing = expected_optional - set(kwargs)
    assert not missing, f"DeeplApi._request_kwargs missed optional keys: {sorted(missing)}"
    sig.bind(translator.translator, ["Hello"], **kwargs)
    sig.bind(translator.translator, "Hello", **kwargs)


def test_text_result_exposes_billed_characters_and_model_type_used() -> None:
    result = deepl.TextResult(
        "Hei",
        "EN",
        billed_characters=5,
        model_type_used="quality_optimized",
    )

    assert result.text == "Hei"
    assert result.detected_source_lang == "EN"
    assert result.billed_characters == 5
    assert result.model_type_used == "quality_optimized"

    translator = DeeplApi("test-key")
    translator._record_result(result)
    assert translator.billed_characters == 5
    assert translator.logged_model_type is True
