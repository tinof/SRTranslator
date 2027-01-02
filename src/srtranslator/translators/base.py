from abc import ABC, abstractmethod
from typing import overload


class Translator(ABC):
    max_char: int
    #: Most cues one request may carry, or None for no limit beyond max_char.
    max_items: int | None = None

    @overload
    def translate(
        self,
        text: str,
        source_language: str,
        destination_language: str,
        context: str | None = None,
    ) -> str: ...

    @overload
    def translate(
        self,
        text: list[str],
        source_language: str,
        destination_language: str,
        context: str | None = None,
    ) -> list[str]: ...

    def translate(
        self,
        text: str | list[str],
        source_language: str,
        destination_language: str,
        context: str | None = None,
    ) -> str | list[str]:
        if isinstance(text, list):
            return self.translate_batch(text, source_language, destination_language, context)
        return self.translate_single(text, source_language, destination_language, context)

    def translate_batch(
        self,
        text: list[str],
        source_language: str,
        destination_language: str,
        context: str | None = None,
    ) -> list[str]:
        # Default implementation: join and split
        joined = "\n".join(text)
        result = self.translate_single(joined, source_language, destination_language, context)
        if len(text) == 1:
            # "".splitlines() is [], which would read as a lost cue.
            return [result]
        return result.splitlines()

    @abstractmethod
    def translate_single(
        self,
        text: str,
        source_language: str,
        destination_language: str,
        context: str | None = None,
    ) -> str: ...

    def quit(self) -> None:  # noqa: B027 - optional to override
        """Cleanup resources. Subclasses can override."""


class TimeOutException(Exception):
    """Translation timed out"""
