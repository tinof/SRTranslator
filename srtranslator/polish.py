"""Deferred proof-reading: save a translation's review state, review it later.

Phase 1 (``srtranslator --no-proofread --proofread-state PATH``) translates,
wraps, saves and fixes as usual, and also writes what the review needs before
wrapping changes it: every cue's in-flight text, its source text and the cues
the translation step flagged. Phase 2 (``run_polish``) restores that state, runs
the unchanged proof-reading stage, then the same wrap and fixer. Its output is
the file an inline ``--proofread`` run would have written.

The state cannot be rebuilt from the source file: SDH filtering and fragment
merging change the cue set, and the review needs the cues as translated.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import shutil
import tempfile
from dataclasses import dataclass
from datetime import timedelta

from srt import Subtitle

from .finishing import Layout, finish
from .proofread import backends
from .proofread.engine import ProofreadOptions, proofread_srt_file
from .proofread.models import ProofreadError
from .proofread.report import ProofreadReport, write_report
from .srt_file import SrtFile

LOG = logging.getLogger("srtranslator")

STATE_VERSION = 1


class PolishStateError(ProofreadError):
    """The state file is missing, unreadable or of another version."""


@dataclass
class PolishState:
    input_path: str
    source_lang: str
    target_lang: str
    layout: Layout
    attention: dict[int, str]
    cues: list[Subtitle]
    #: Cue index -> source text, as SrtFile.raw_contents holds it.
    sources: dict[int, str]


def _microseconds(value: timedelta) -> int:
    return value // timedelta(microseconds=1)


def write_state(sub: SrtFile, path: str, src: str, dest: str, layout: Layout) -> None:
    """Save what the review of ``sub`` needs. Call it after translate(), before wrapping.

    A state file left by an earlier run is removed first, so a write that fails
    leaves no state rather than a stale one.
    """
    payload = {
        "version": STATE_VERSION,
        "input": sub.filepath,
        "source_lang": src,
        "target_lang": dest,
        "layout": layout.to_dict(),
        "attention": {str(index): reason for index, reason in sub.attention.items()},
        "cues": [
            {
                "index": cue.index,
                "start_us": _microseconds(cue.start),
                "end_us": _microseconds(cue.end),
                "content": cue.content,
                "source": sub.raw_contents.get(cue.index, ""),
                "proprietary": cue.proprietary,
            }
            for cue in sub.subtitles
        ],
    }
    with contextlib.suppress(FileNotFoundError):
        os.unlink(path)
    partial = f"{path}.part"
    with open(partial, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    os.replace(partial, path)


def load_state(path: str) -> PolishState:
    """Read a state file written by write_state().

    Raises:
        PolishStateError: the file is missing, is not JSON, or is not a
            version-1 state.
    """
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError) as error:
        raise PolishStateError(f"Cannot read the proof-reading state {path}: {error}") from error

    version = payload.get("version") if isinstance(payload, dict) else None
    if version != STATE_VERSION:
        raise PolishStateError(
            f"{path} is not a version-{STATE_VERSION} proof-reading state (version {version!r})"
        )
    try:
        cues = [
            Subtitle(
                index=int(cue["index"]),
                start=timedelta(microseconds=int(cue["start_us"])),
                end=timedelta(microseconds=int(cue["end_us"])),
                content=str(cue["content"]),
                proprietary=str(cue.get("proprietary", "")),
            )
            for cue in payload["cues"]
        ]
        return PolishState(
            input_path=str(payload["input"]),
            source_lang=str(payload["source_lang"]),
            target_lang=str(payload["target_lang"]),
            layout=Layout(**payload["layout"]),
            attention={int(index): str(reason) for index, reason in payload["attention"].items()},
            cues=cues,
            sources={int(cue["index"]): str(cue["source"]) for cue in payload["cues"]},
        )
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise PolishStateError(f"{path} is not a usable proof-reading state: {error!r}") from error


class _RestoredSrt(SrtFile):
    """An SrtFile in the state translate() left it in, rebuilt from a state file."""

    def __init__(self, state: PolishState) -> None:
        # No super().__init__(): it reads and cleans the input file, and the cues
        # here are already the cleaned, translated ones.
        self.filepath = state.input_path
        self.backup_file = ""
        self.subtitles = list(state.cues)
        self.raw_contents = dict(state.sources)
        self.start_from = 0
        self.current_subtitle = len(self.subtitles)
        self.progress_callback = lambda *args, **kwargs: None
        self.keep_italics = False
        self.attention = dict(state.attention)

    def _delete_backup(self) -> None:
        """Nothing to delete: a restored file has no translation backup."""


def build_backend(name: str, model: str, thinking: str):
    return backends.from_env(name, model=model, thinking_level=thinking)


def _fail(report_path: str, model: str, thinking: str, message: str) -> int:
    """Report a polish that never reached the model, then exit 1."""
    LOG.error("Proof-reading failed: %s", message)
    report = ProofreadReport(
        status="error", model=model, thinking_level=thinking, prompt_digest="", error=message
    )
    try:
        write_report(report, report_path)
    except OSError as error:
        LOG.error("Could not write the proof-reading report to %s: %s", report_path, error)
    return 1


def run_polish(
    state_path: str,
    output: str,
    *,
    backend_name: str = "gemini",
    model: str | None = None,
    thinking: str | None = None,
) -> int:
    """Review a saved translation and write the corrected subtitle to ``output``.

    Always writes ``<output>.proofread.json``. Writes ``output`` only when at
    least one correction was applied and wrapping and the fixer succeeded, so a
    file already there is replaced whole or not at all.

    Returns 0 when the review reached a verdict, whether or not it changed
    anything, and 1 when it failed: no credentials, an API error, a bad state or
    a fixer failure.
    """
    provider = backends.provider(backend_name)
    model = model or provider.default_model()
    thinking = thinking or provider.default_thinking_level()
    report_path = f"{output}.proofread.json"

    try:
        state = load_state(state_path)
        backend = build_backend(backend_name, model, thinking)
    except Exception as error:  # noqa: BLE001 - the caller reads the report and exit status
        return _fail(report_path, model, thinking, str(error))

    sub = _RestoredSrt(state)
    options = ProofreadOptions(
        model=model,
        thinking_level=thinking,
        target_cps=state.layout.target_cps,
        wrap_limit=state.layout.wrap_limit,
        max_lines=state.layout.max_lines,
    )
    try:
        result = proofread_srt_file(
            sub, backend, options, state.source_lang, state.target_lang, report_for=output
        )
    except Exception as error:  # noqa: BLE001 - the caller reads the report and exit status
        return _fail(report_path, model, thinking, f"{type(error).__name__}: {error}")

    print(result.summary())
    if result.status == "error":
        return 1
    if not result.changed:
        return 0

    failure = _write_output(sub, state, output)
    if failure:
        LOG.error("%s, so %s was not written", failure, output)
        _mark_report_failed(result.report_path, failure)
        return 1
    LOG.info("Proof-read subtitle saved to %s", output)
    return 0


def _write_output(sub: SrtFile, state: PolishState, output: str) -> str:
    """Finish the reviewed cues in a private directory, then move the file into place.

    fix-finnish-subs edits its file in place and leaves a .bak beside it when it
    fails. Running it in a work directory next to ``output`` keeps both away from
    the file the caller already has, and keeps the final rename atomic.

    Returns why the file could not be written, or "" when it was.
    """
    work = ""
    try:
        work = tempfile.mkdtemp(prefix=".polish-", dir=os.path.dirname(os.path.abspath(output)))
        draft = os.path.join(work, os.path.basename(output))
        if not finish(sub, state.target_lang, draft, state.layout, report_for=output):
            return "fix-finnish-subs failed"
        os.replace(draft, output)
    except Exception as error:  # noqa: BLE001 - reported through the exit status
        return f"{type(error).__name__}: {error}"
    finally:
        if work:
            shutil.rmtree(work, ignore_errors=True)
    return ""


def _mark_report_failed(report_path: str, reason: str) -> None:
    """Turn an "applied" report into an error one, keeping its usage and cost.

    The review was paid for, but its corrections never reached a file.
    """
    if not report_path:
        return
    try:
        with open(report_path, encoding="utf-8") as handle:
            payload = json.load(handle)
        payload["status"] = "error"
        payload["error"] = f"{reason}; the corrections were not written"
        with open(report_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    except (OSError, ValueError) as error:
        LOG.error("Could not update the proof-reading report %s: %s", report_path, error)
