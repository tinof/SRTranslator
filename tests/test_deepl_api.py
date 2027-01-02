import logging
from typing import Any

import pytest

from srtranslator.translators import deepl_api
from srtranslator.translators.deepl_api import DeeplApi


class FakeTextResult:
    def __init__(
        self,
        text: str,
        billed_characters: int = 0,
        model_type_used: str | None = None,
        tag_handling_version: str | None = None,
    ) -> None:
        self.text = text
        self.billed_characters = billed_characters
        self.model_type_used = model_type_used
        if tag_handling_version is not None:
            self.tag_handling_version = tag_handling_version


class FakeClient:
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key
        self.calls = []

    def translate_text(
        self, text: str | list[str], **kwargs: Any
    ) -> FakeTextResult | list[FakeTextResult]:
        self.calls.append({"text": text, **kwargs})
        tag_version = kwargs.get("tag_handling_version")
        if isinstance(text, list):
            return [
                FakeTextResult(f"translated {item}", len(item), "quality_optimized", tag_version)
                for item in text
            ]
        return FakeTextResult(f"translated {text}", len(text), "quality_optimized", tag_version)


@pytest.fixture
def fake_client(monkeypatch: pytest.MonkeyPatch) -> list[FakeClient]:
    created = []

    def factory(api_key: str) -> FakeClient:
        client = FakeClient(api_key)
        created.append(client)
        return client

    monkeypatch.setattr(deepl_api.deepl, "DeepLClient", factory)
    return created


def test_defaults_to_next_gen_model_and_auto_source(fake_client: list[FakeClient]) -> None:
    DeeplApi("key").translate_single("Hello", "auto", "es")

    call = fake_client[0].calls[0]
    assert call["model_type"] == "quality_optimized"
    assert call["source_lang"] is None
    assert call["target_lang"] == "es"


def test_formatting_options_are_still_forwarded(fake_client: list[FakeClient]) -> None:
    """The options added alongside context must survive the client rewrite."""
    DeeplApi("key").translate_single("Hello", "en", "es")

    call = fake_client[0].calls[0]
    assert call["preserve_formatting"] is True
    assert call["tag_handling"] == "xml"
    assert call["split_sentences"] == "nonewlines"


def test_explicit_source_language_is_forwarded(fake_client: list[FakeClient]) -> None:
    DeeplApi("key").translate_single("Hello", "en", "es")

    assert fake_client[0].calls[0]["source_lang"] == "en"


def test_global_and_chunk_context_are_joined(fake_client: list[FakeClient]) -> None:
    translator = DeeplApi("key", context="A spy movie")
    translator.translate_single("Hello", "en", "es", context="Hi\nThere")

    assert fake_client[0].calls[0]["context"] == "A spy movie\n\nHi\nThere"


def test_context_omitted_when_empty(fake_client: list[FakeClient]) -> None:
    DeeplApi("key").translate_single("Hello", "en", "es")

    assert "context" not in fake_client[0].calls[0]


@pytest.mark.parametrize("target", ["es", "en-GB", "ZH-HANS", "fi", "sv"])
def test_custom_instructions_forwarded_for_every_target(
    fake_client: list[FakeClient], target: str
) -> None:
    """DeepL does not restrict instructions by target language.

    Verified against the live API: Finnish and Swedish are both accepted and
    the instruction is honoured, so this class must not invent an allowlist.
    """
    translator = DeeplApi("key", custom_instructions=["Keep names untranslated"])
    translator.translate_single("Hello", "en", target)

    assert fake_client[0].calls[0]["custom_instructions"] == ["Keep names untranslated"]


def test_custom_instructions_allowed_with_latency_model(fake_client: list[FakeClient]) -> None:
    """Verified against the live API: the combination works and is honoured."""
    translator = DeeplApi("key", model_type="latency_optimized", custom_instructions=["Keep names"])
    translator.translate_single("Hello", "en", "es")

    call = fake_client[0].calls[0]
    assert call["model_type"] == "latency_optimized"
    assert call["custom_instructions"] == ["Keep names"]


def test_too_many_custom_instructions_rejected(fake_client: list[FakeClient]) -> None:
    with pytest.raises(ValueError, match="at most"):
        DeeplApi("key", custom_instructions=[f"rule {i}" for i in range(11)])


def test_overlong_custom_instruction_rejected(fake_client: list[FakeClient]) -> None:
    with pytest.raises(ValueError, match="300"):
        DeeplApi("key", custom_instructions=["x" * 301])


def test_batch_returns_strings_and_sums_billed_characters(fake_client: list[FakeClient]) -> None:
    translator = DeeplApi("key")
    result = translator.translate_batch(["one", "two"], "en", "es")

    assert result == ["translated one", "translated two"]
    assert translator.billed_characters == len("one") + len("two")


def test_translate_dispatches_list_to_batch(fake_client: list[FakeClient]) -> None:
    translator = DeeplApi("key")

    assert translator.translate(["one"], "en", "es") == ["translated one"]
    assert isinstance(fake_client[0].calls[0]["text"], list)


def test_model_used_logged_once(
    fake_client: list[FakeClient], caplog: pytest.LogCaptureFixture
) -> None:
    translator = DeeplApi("key")

    with caplog.at_level(logging.INFO, logger="srtranslator"):
        translator.translate_single("one", "en", "es")
        translator.translate_single("two", "en", "es")

    assert sum("DeepL model used" in r.message for r in caplog.records) == 1


def test_quit_without_any_call_does_not_raise(fake_client: list[FakeClient]) -> None:
    DeeplApi("key").quit()


def test_stray_xml_characters_are_escaped_in_text_and_context(
    fake_client: list[FakeClient],
) -> None:
    """In XML mode DeepL parses text and context; a bare "&" failed the whole request."""
    ad = "AI translation & ad-free subs"
    DeeplApi("key").translate_batch([ad, "3 < 5", "<i>Tom & Jerry</i>"], "nl", "fi", ad)

    call = fake_client[0].calls[0]
    assert call["text"] == [
        "AI translation &amp; ad-free subs",
        "3 &lt; 5",
        "<i>Tom &amp; Jerry</i>",
    ]
    assert call["context"] == "AI translation &amp; ad-free subs"


def test_existing_xml_entities_are_left_alone_but_html_ones_are_escaped(
    fake_client: list[FakeClient],
) -> None:
    DeeplApi("key").translate_single("a &amp; b &#233; &nbsp; c", "en", "fi")

    assert fake_client[0].calls[0]["text"] == "a &amp; b &#233; &amp;nbsp; c"


def test_result_entities_are_unescaped(
    fake_client: list[FakeClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """DeepL returns XML-escaped text, including a plain ">" as "&gt;"."""
    monkeypatch.setattr(
        FakeClient,
        "translate_text",
        lambda self, text, **kwargs: [FakeTextResult("<i>3 &lt; 5 &gt; 1</i> &amp; &quot;x&quot;")],
    )

    assert DeeplApi("key").translate_batch(["x"], "en", "fi") == ['<i>3 < 5 > 1</i> & "x"']


def test_no_escaping_without_xml_tag_handling(fake_client: list[FakeClient]) -> None:
    DeeplApi("key", tag_handling=None).translate_single("a & b < c", "en", "fi")

    assert fake_client[0].calls[0]["text"] == "a & b < c"


def test_an_oversized_batch_is_split_into_requests_of_max_items(
    fake_client: list[FakeClient],
) -> None:
    translator = DeeplApi("key")
    texts = [f"line {i}" for i in range(120)]

    result = translator.translate_batch(texts, "en", "fi")

    assert result == [f"translated line {i}" for i in range(120)]
    assert [len(call["text"]) for call in fake_client[0].calls] == [50, 50, 20]


def test_batch_skips_empty_and_whitespace_texts(fake_client: list[FakeClient]) -> None:
    translator = DeeplApi("key")

    result = translator.translate_batch(["Hello", "", "  ", "World"], "en", "fi")

    assert result == ["translated Hello", "", "  ", "translated World"]
    assert len(fake_client[0].calls) == 1
    assert fake_client[0].calls[0]["text"] == ["Hello", "World"]


@pytest.mark.parametrize("texts", [[], ["", "  ", "\n\t"]])
def test_batch_of_only_empty_texts_sends_no_request(
    fake_client: list[FakeClient], texts: list[str]
) -> None:
    translator = DeeplApi("key")

    result = translator.translate_batch(texts, "en", "fi")

    assert result == texts
    assert fake_client[0].calls == []


def test_batch_chunks_only_non_empty_texts_by_max_items(fake_client: list[FakeClient]) -> None:
    translator = DeeplApi("key")
    texts = []
    expected = []
    for i in range(50):
        texts.extend([f"line {i}", ""])
        expected.extend([f"translated line {i}", ""])

    result = translator.translate_batch(texts, "en", "fi")

    assert result == expected
    assert [len(call["text"]) for call in fake_client[0].calls] == [50]


@pytest.mark.parametrize("text", ["", "  ", "\n\t"])
def test_translate_single_skips_empty_or_whitespace_text(
    fake_client: list[FakeClient], text: str
) -> None:
    translator = DeeplApi("key")

    result = translator.translate_single(text, "en", "fi")

    assert result == text
    assert fake_client[0].calls == []


def test_tag_handling_version_sent_when_set(fake_client: list[FakeClient]) -> None:
    DeeplApi("key", tag_handling_version="v2").translate_single("Hello", "en", "fi")

    assert fake_client[0].calls[0]["tag_handling_version"] == "v2"


def test_tag_handling_version_omitted_when_unset(fake_client: list[FakeClient]) -> None:
    DeeplApi("key").translate_single("Hello", "en", "fi")

    assert "tag_handling_version" not in fake_client[0].calls[0]


def test_tag_handling_version_logged_once(
    fake_client: list[FakeClient], caplog: pytest.LogCaptureFixture
) -> None:
    translator = DeeplApi("key", tag_handling_version="v2")

    with caplog.at_level(logging.INFO, logger="srtranslator"):
        translator.translate_single("one", "en", "fi")
        translator.translate_single("two", "en", "fi")

    version_records = [
        r.message for r in caplog.records if "DeepL tag handling version" in r.message
    ]
    assert version_records == ["DeepL tag handling version used: v2"]


def test_missing_tag_handling_version_attribute_logs_nothing(
    fake_client: list[FakeClient], monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Older deepl TextResult objects do not have a tag_handling_version attribute."""
    monkeypatch.setattr(
        FakeClient,
        "translate_text",
        lambda self, text, **kwargs: FakeTextResult(
            f"translated {text}", len(text), "quality_optimized"
        ),
    )
    translator = DeeplApi("key", tag_handling_version="v2")

    with caplog.at_level(logging.INFO, logger="srtranslator"):
        translator.translate_single("one", "en", "fi")

    assert not any("tag handling version" in r.message.lower() for r in caplog.records)


def test_style_rule_sent_when_set(fake_client: list[FakeClient]) -> None:
    DeeplApi("key", style_rule="sr-123").translate_single("Hello", "auto", "fi")

    call = fake_client[0].calls[0]
    assert call["style_rule"] == "sr-123"
    assert "translation_memory" not in call
    assert "translation_memory_threshold" not in call


def test_translation_memory_sent_when_set(fake_client: list[FakeClient]) -> None:
    DeeplApi("key", translation_memory="tm-123").translate_single("Hello", "auto", "fi")

    call = fake_client[0].calls[0]
    assert call["translation_memory"] == "tm-123"
    assert "style_rule" not in call
    assert "translation_memory_threshold" not in call


@pytest.mark.parametrize("threshold", [0, 75, 100])
def test_translation_memory_threshold_sent_when_set(
    fake_client: list[FakeClient], threshold: int
) -> None:
    translator = DeeplApi(
        "key",
        translation_memory="tm-123",
        translation_memory_threshold=threshold,
    )
    translator.translate_single("Hello", "en", "fi")

    call = fake_client[0].calls[0]
    assert call["translation_memory"] == "tm-123"
    assert call["translation_memory_threshold"] == threshold


def test_style_rule_and_translation_memory_omitted_when_unset(
    fake_client: list[FakeClient],
) -> None:
    DeeplApi("key").translate_single("Hello", "en", "fi")

    call = fake_client[0].calls[0]
    assert "style_rule" not in call
    assert "translation_memory" not in call
    assert "translation_memory_threshold" not in call


def test_translation_memory_threshold_without_memory_rejected(
    fake_client: list[FakeClient],
) -> None:
    with pytest.raises(ValueError, match="translation_memory"):
        DeeplApi("key", translation_memory_threshold=80)


@pytest.mark.parametrize("threshold", [-1, 101])
def test_translation_memory_threshold_out_of_range_rejected(
    fake_client: list[FakeClient], threshold: int
) -> None:
    with pytest.raises(ValueError, match="0 and 100"):
        DeeplApi("key", translation_memory="tm-123", translation_memory_threshold=threshold)
