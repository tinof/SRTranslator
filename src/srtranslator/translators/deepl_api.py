import logging
import re
from typing import Any, cast
from xml.sax.saxutils import unescape

import deepl

from .base import Translator

LOG = logging.getLogger("srtranslator")

# Verified against the live API: DeepL enforces both of these and returns a clear
# Bad request when either is exceeded, so failing fast here saves a round trip.
# It does NOT restrict custom_instructions by target language, and it does NOT
# reject them with latency_optimized, so this class imposes neither.
MAX_CUSTOM_INSTRUCTIONS = 10
MAX_CUSTOM_INSTRUCTION_CHARS = 300

# With tag_handling="xml" DeepL parses every text AND the context as XML, and one
# stray "&" or "<" fails the whole request ("Tag handling parsing failed"). Only
# XML's predefined and numeric entities survive as-is: an HTML entity such as
# &nbsp; is undefined in XML, so its "&" is escaped too and round-trips as text.
_BARE_AMPERSAND = re.compile(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)")
# A "<" that does not open or close a tag, such as "3 < 5" or "<<".
_BARE_LESS_THAN = re.compile(r"<(?!/?[A-Za-z][\w:.-]*(?:\s[^<>]*)?/?>)")
_XML_UNESCAPES = {"&quot;": '"', "&apos;": "'"}


def xml_escape_text(text: str) -> str:
    """Escape the characters that would make subtitle text invalid XML, keeping tags."""
    return _BARE_LESS_THAN.sub("&lt;", _BARE_AMPERSAND.sub("&amp;", text))


def xml_unescape_text(text: str) -> str:
    """Undo the entities DeepL returns in XML mode (it also escapes a plain ">")."""
    return unescape(text, _XML_UNESCAPES)


class DeeplApi(Translator):
    # Context is free and requests are billed per character, so bigger requests
    # only save round trips. DeepL documents a limit of 50 texts per request; it
    # accepted 51 when tested, but the documented limit is the one to rely on.
    max_char = 5000
    max_items = 50

    def __init__(
        self,
        api_key: str,
        context: str | None = None,
        model_type: str | None = "quality_optimized",
        preserve_formatting: bool = True,
        tag_handling: str | None = "xml",
        split_sentences: str | None = "nonewlines",
        custom_instructions: list[str] | None = None,
        glossary_id: str | None = None,
        tag_handling_version: str | None = None,
        style_rule: str | None = None,
        translation_memory: str | None = None,
        translation_memory_threshold: int | None = None,
    ) -> None:
        if custom_instructions:
            if len(custom_instructions) > MAX_CUSTOM_INSTRUCTIONS:
                raise ValueError(
                    f"DeepL accepts at most {MAX_CUSTOM_INSTRUCTIONS} custom instructions, "
                    f"got {len(custom_instructions)}."
                )
            if any(len(i) > MAX_CUSTOM_INSTRUCTION_CHARS for i in custom_instructions):
                raise ValueError(
                    "Each DeepL custom instruction is limited to "
                    f"{MAX_CUSTOM_INSTRUCTION_CHARS} characters."
                )

        if translation_memory_threshold is not None:
            if not translation_memory:
                raise ValueError("translation_memory_threshold requires translation_memory.")
            if isinstance(translation_memory_threshold, bool) or not (
                0 <= translation_memory_threshold <= 100
            ):
                raise ValueError("translation_memory_threshold must be between 0 and 100.")

        self.translator = deepl.DeepLClient(api_key)
        self.context = context
        self.model_type = model_type
        self.preserve_formatting = preserve_formatting
        self.tag_handling = tag_handling
        self.tag_handling_version = tag_handling_version
        self.split_sentences = split_sentences
        self.custom_instructions = custom_instructions
        self.glossary_id = glossary_id
        self.style_rule = style_rule
        self.translation_memory = translation_memory
        self.translation_memory_threshold = translation_memory_threshold
        self.billed_characters = 0
        self.logged_model_type = False  # Only log once
        self.logged_tag_handling_version = False  # Only log once

    def _request_kwargs(
        self,
        source_language: str | None,
        destination_language: str,
        context: str | None,
    ) -> dict[str, Any]:
        """Build the keyword arguments for one translate_text call."""
        kwargs: dict[str, Any] = {
            # DeepL expects no source_lang at all for auto detection
            "source_lang": None
            if not source_language or source_language.lower() == "auto"
            else source_language,
            "target_lang": destination_language,
            "model_type": self.model_type,
        }

        # Combine global context and dynamic context
        combined_context = [c for c in (self.context, context) if c]
        if combined_context:
            kwargs["context"] = self._to_request_text("\n\n".join(combined_context))

        # Formatting and tag handling options
        if self.preserve_formatting:
            kwargs["preserve_formatting"] = self.preserve_formatting
        if self.tag_handling:
            kwargs["tag_handling"] = self.tag_handling
        if self.tag_handling_version:
            kwargs["tag_handling_version"] = self.tag_handling_version
        if self.split_sentences:
            kwargs["split_sentences"] = self.split_sentences

        if self.custom_instructions:
            kwargs["custom_instructions"] = self.custom_instructions

        # A glossary is tied to a language pair, so DeepL requires an explicit
        # source language with it. Under auto-detection it is left out.
        if self.glossary_id and kwargs["source_lang"]:
            kwargs["glossary"] = self.glossary_id

        if self.style_rule:
            kwargs["style_rule"] = self.style_rule
        if self.translation_memory:
            kwargs["translation_memory"] = self.translation_memory
        if self.translation_memory_threshold is not None:
            kwargs["translation_memory_threshold"] = self.translation_memory_threshold

        return kwargs

    def _to_request_text(self, text: str) -> str:
        return xml_escape_text(text) if self.tag_handling == "xml" else text

    def _from_result_text(self, text: str) -> str:
        return xml_unescape_text(text) if self.tag_handling == "xml" else text

    def _record_result(self, result: deepl.TextResult) -> None:
        """Accumulate billing and log the model and tag handling version used, once."""
        billed = getattr(result, "billed_characters", None)
        if billed:
            self.billed_characters += billed

        if not self.logged_model_type:
            model_used = getattr(result, "model_type_used", None)
            if model_used:
                self.logged_model_type = True
                LOG.info("DeepL model used: %s", model_used)

        if not self.logged_tag_handling_version:
            tag_version = getattr(result, "tag_handling_version", None)
            if tag_version:
                self.logged_tag_handling_version = True
                LOG.info("DeepL tag handling version used: %s", tag_version)

    def translate_single(
        self,
        text: str,
        source_language: str,
        destination_language: str,
        context: str | None = None,
    ) -> str:
        if not text.strip():
            return text
        # One text in, one result out; the client types both shapes as a union.
        result = cast(
            deepl.TextResult,
            self.translator.translate_text(
                self._to_request_text(text),
                **self._request_kwargs(source_language, destination_language, context),
            ),
        )
        self._record_result(result)
        return self._from_result_text(result.text)

    def translate_batch(
        self,
        text: list[str],
        source_language: str,
        destination_language: str,
        context: str | None = None,
    ) -> list[str]:
        # DeepL takes a list natively, up to max_items texts per request, and
        # rejects empty strings in the list. SrtFile plans its requests within
        # max_items; any other caller (AssFile) is split here.
        translated = list(text)
        indices = [i for i, item in enumerate(text) if item.strip()]
        if not indices:
            return translated

        kwargs = self._request_kwargs(source_language, destination_language, context)
        batch_size = self.max_items or len(indices)
        for start in range(0, len(indices), batch_size):
            chunk_indices = indices[start : start + batch_size]
            results = cast(
                list[deepl.TextResult],
                self.translator.translate_text(
                    [self._to_request_text(text[i]) for i in chunk_indices],
                    **kwargs,
                ),
            )
            for idx, result in zip(chunk_indices, results, strict=True):
                self._record_result(result)
                translated[idx] = self._from_result_text(result.text)
        return translated

    def quit(self) -> None:
        if self.billed_characters:
            LOG.info("DeepL billed characters: %d", self.billed_characters)
