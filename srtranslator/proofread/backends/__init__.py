"""Model backends for the proof-reading stage."""

from __future__ import annotations

from types import ModuleType

from . import claude, gemini
from .base import ProofreadBackend
from .fake import FakeBackend

__all__ = ["FakeBackend", "ProofreadBackend", "from_env", "provider"]


def provider(name: str) -> ModuleType:
    """The module behind a --proofread-backend name: its defaults and credentials.

    Any name but "claude" is Gemini, so the fake backend keeps Gemini's defaults.
    """
    return claude if name == "claude" else gemini


def from_env(
    name: str, *, model: str | None = None, thinking_level: str | None = None
) -> ProofreadBackend:
    """A configured reviewing model, built from the ambient credentials.

    Raises:
        BackendUnavailable: the SDK is missing or no credentials are set.
    """
    if name == "claude":
        return claude.ClaudeBackend.from_env(model=model, effort=thinking_level)
    return gemini.GeminiBackend.from_env(model=model, thinking_level=thinking_level)
