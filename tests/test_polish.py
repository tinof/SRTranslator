"""Deferred proof-reading: the phase-1 state file and the phase-2 polish run."""

import json
from pathlib import Path
from typing import Any

import pytest

from srtranslator import __main__ as cli
from srtranslator import polish, trans_cli
from srtranslator.finishing import Layout
from srtranslator.proofread.backends.fake import FakeBackend
from srtranslator.srt_file import SrtFile

pytest.importorskip("pydantic")

SOURCE = """1
00:00:01,000 --> 00:00:06,000
I saw her leave the bank just after six that evening.

2
00:00:07,000 --> 00:00:10,000
-Are you sure?
-Quite sure.

3
00:00:11,000 --> 00:00:14,000
<i>She took the case with her.</i>

4
00:00:15,000 --> 00:00:19,000
Remember the name Copperfield Industries.
"""

#: What the fake DeepL returns. Cue 4 comes back unchanged, so the translation
#: step flags it as untranslated and the state must carry that flag.
TRANSLATIONS = {
    "I saw her leave the bank just after six that evening.": (
        "Näin hänen lähtevän penkiltä juuri kuuden jälkeen sinä iltana."
    ),
    "-Are you sure?////-Quite sure.": "-Oletko varma?////-Aivan varma.",
    "<i>She took the case with her.</i>": "<i>Hän otti laukun mukaansa.</i>",
}


def patch(
    cue_id: int, before: str, after: str, category: str = "wrong_sense"
) -> dict[str, int | str]:
    return {
        "id": cue_id,
        "before": before,
        "after": after,
        "category": category,
        "severity": "major",
        "source_evidence": "the original",
        "reason": "the meaning",
    }


PATCHES = [
    patch(
        1,
        "Näin hänen lähtevän penkiltä juuri kuuden jälkeen sinä iltana.",
        "Näin hänen lähtevän pankista juuri kuuden jälkeen sinä iltana.",
    ),
    patch(2, "-Oletko varma?\n-Aivan varma.", "-Oletko varma?\n-Ihan varma.", "idiom"),
    patch(3, "Hän otti laukun mukaansa.", "Hän vei salkun mukanaan."),
]


class FakeDeepL:
    max_char = 5000
    max_items = 50

    def __init__(self, **kwargs: object) -> None:
        pass

    def translate(
        self,
        text: str | list[str],
        source_language: str,
        destination_language: str,
        context: str | None = None,
    ) -> str | list[str]:
        if isinstance(text, list):
            return [TRANSLATIONS.get(line, line) for line in text]
        return TRANSLATIONS.get(text, text)

    def quit(self) -> None:
        pass


@pytest.fixture
def fixer_calls(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """fix-finnish-subs stand-in that edits the file in place, as the real one does."""
    calls = []

    def fake_fixer(
        self: SrtFile,
        filepath: str,
        command: str = "fix-finnish-subs",
        args: list[str] | None = None,
    ) -> dict[str, Any]:
        calls.append([filepath, *(args or [])])
        with open(filepath, encoding="utf-8") as handle:
            text = handle.read()
        with open(filepath, "w", encoding="utf-8") as handle:
            handle.write(text.replace("iltana", "illalla"))
        return {"success": True, "stdout": "", "stderr": "", "returncode": 0}

    monkeypatch.setattr(SrtFile, "run_external_fixer", fake_fixer)
    return calls


@pytest.fixture
def pipeline(monkeypatch: pytest.MonkeyPatch, fixer_calls: list[list[str]]) -> list[list[str]]:
    monkeypatch.setitem(cli.BUILTIN_TRANSLATORS, "deepl-api", FakeDeepL)
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_USE_VERTEX"):
        monkeypatch.delenv(name, raising=False)
    return fixer_calls


def source_in(directory: Path) -> Path:
    directory.mkdir(exist_ok=True)
    path = directory / "tt1.src.srt"
    path.write_text(SOURCE, encoding="utf-8")
    return path


def phase_one(tmp_path: Path) -> tuple[Path, Path]:
    """srtranslator-trans --defer-proofread, as the add-on runs it."""
    source = source_in(tmp_path / "deferred")
    state = tmp_path / "deferred" / "state.json"
    assert trans_cli.main(["-s", "en", "--defer-proofread", str(state), str(source)]) == 0
    return state, tmp_path / "deferred" / "tt1.fi.srt"


def use_backend(
    monkeypatch: pytest.MonkeyPatch, backend: FakeBackend
) -> list[tuple[str, str, str]]:
    seen = []

    def fake_build(name: str, model: str, thinking: str) -> FakeBackend:
        seen.append((name, model, thinking))
        return backend

    monkeypatch.setattr(polish, "build_backend", fake_build)
    return seen


def polish_run(state: Path, output: Path, backend: str = "claude") -> int:
    return trans_cli.main(
        ["--polish", str(state), "--output", str(output), "--proofread-backend", backend]
    )


# --- phase 1 + phase 2 against the inline review ------------------------------


def test_deferred_polish_writes_what_the_inline_review_writes(
    pipeline: list[list[str]], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    source = source_in(tmp_path / "inline")
    inline_out = tmp_path / "inline" / "tt1.fi.srt"
    inline_backend = FakeBackend(PATCHES)
    monkeypatch.setattr(cli, "build_proofread_backend", lambda args, options: inline_backend)
    argv = trans_cli.build_srtranslator_argv(source, inline_out, "en", "fi")
    assert cli.main([*argv, "--proofread"]) == 0

    state, phase_one_out = phase_one(tmp_path)
    deferred_backend = FakeBackend(PATCHES)
    use_backend(monkeypatch, deferred_backend)
    polished = tmp_path / "deferred" / "polished.fi.srt"

    assert polish_run(state, polished) == 0

    # The deferred review was shown exactly what the inline one was: the same
    # cues, source text and CHECK line for the cue left untranslated.
    assert deferred_backend.calls == inline_backend.calls
    assert "  CHECK:" in deferred_backend.calls[0]["user_content"]
    expected = inline_out.read_bytes()
    assert polished.read_bytes() == expected
    assert "pankista" in expected.decode("utf-8")
    assert "<i>Hän vei salkun mukanaan.</i>" in expected.decode("utf-8")
    assert "-Oletko varma?\n-Ihan varma." in expected.decode("utf-8")
    # The fixer ran on the polished text before it was put in place.
    assert "illalla" in expected.decode("utf-8")
    # Phase 1 is the unreviewed translation, and it is left alone.
    assert "penkiltä" in phase_one_out.read_text(encoding="utf-8")
    assert pipeline[-1][-1] == f"{polished}.fixer-report.txt"

    report = json.loads((tmp_path / "deferred" / "polished.fi.srt.proofread.json").read_text())
    assert report["status"] == "applied"
    assert len(report["applied"]) == 3
    # Nothing but the output, its report and phase 1's files is left behind: the
    # draft and anything the fixer wrote beside it went with the work directory.
    assert sorted(p.name for p in (tmp_path / "deferred").iterdir()) == [
        "polished.fi.srt",
        "polished.fi.srt.proofread.json",
        "state.json",
        "tt1.fi.srt",
        "tt1.src.srt",
    ]


def test_phase_one_review_flag_is_off_and_the_untranslated_cue_is_kept(
    pipeline: list[list[str]], tmp_path: Path
) -> None:
    state, _ = phase_one(tmp_path)
    restored = polish.load_state(str(state))

    assert restored.attention == {4: "untranslated"}
    assert not (tmp_path / "deferred" / "tt1.fi.srt.proofread.json").exists()


def test_no_accepted_patch_writes_no_output_and_exits_zero(
    pipeline: list[list[str]], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    state, _ = phase_one(tmp_path)
    fixer_runs = len(pipeline)
    # The guards refuse this one: it does not quote the cue it claims to fix.
    use_backend(monkeypatch, FakeBackend([patch(1, "Jotain muuta.", "Jotain.")]))
    polished = tmp_path / "deferred" / "polished.fi.srt"

    assert polish_run(state, polished) == 0

    assert not polished.exists()
    report = json.loads((tmp_path / "deferred" / "polished.fi.srt.proofread.json").read_text())
    assert report["status"] == "applied"
    assert report["applied"] == []
    assert len(report["rejected"]) == 1
    assert len(pipeline) == fixer_runs  # nothing to fix, so the fixer never ran


def test_a_backend_error_exits_one_without_output(
    pipeline: list[list[str]], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    state, _ = phase_one(tmp_path)
    use_backend(monkeypatch, FakeBackend(error=RuntimeError("overloaded")))
    polished = tmp_path / "deferred" / "polished.fi.srt"

    assert polish_run(state, polished) == 1

    assert not polished.exists()
    report = json.loads((tmp_path / "deferred" / "polished.fi.srt.proofread.json").read_text())
    assert report["status"] == "error"
    assert "overloaded" in report["error"]


def test_a_fixer_failure_exits_one_and_keeps_the_previous_file(
    pipeline: list[list[str]], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    state, phase_one_out = phase_one(tmp_path)
    before = phase_one_out.read_bytes()
    use_backend(monkeypatch, FakeBackend(PATCHES))

    def failing_fixer(
        self: SrtFile,
        filepath: str,
        command: str = "fix-finnish-subs",
        args: list[str] | None = None,
    ) -> dict[str, Any]:
        return {"success": False, "stdout": "", "stderr": "broken", "returncode": 2}

    monkeypatch.setattr(SrtFile, "run_external_fixer", failing_fixer)

    # The add-on may point --output at phase 1's own file.
    assert polish_run(state, phase_one_out) == 1

    assert phase_one_out.read_bytes() == before
    leftovers = [p.name for p in (tmp_path / "deferred").iterdir() if p.name.startswith(".")]
    assert leftovers == []
    # The review was paid for, so the report keeps its usage, but it says the
    # corrections never reached a file.
    report = json.loads((tmp_path / "deferred" / "tt1.fi.srt.proofread.json").read_text())
    assert report["status"] == "error"
    assert "fix-finnish-subs failed" in report["error"]
    assert len(report["applied"]) == 3
    assert report["usage"]["prompt_tokens"] > 0


def test_an_output_that_cannot_be_replaced_exits_one(
    pipeline: list[list[str]], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    state, _ = phase_one(tmp_path)
    use_backend(monkeypatch, FakeBackend(PATCHES))
    blocked = tmp_path / "deferred" / "polished.fi.srt"
    blocked.mkdir()

    assert polish_run(state, blocked) == 1

    assert blocked.is_dir()
    report = json.loads((tmp_path / "deferred" / "polished.fi.srt.proofread.json").read_text())
    assert report["status"] == "error"


def test_polish_needs_no_deepl_key_and_defaults_to_sonnet_at_medium(
    pipeline: list[list[str]], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    state, _ = phase_one(tmp_path)
    monkeypatch.delenv("DEEPL_API_KEY", raising=False)
    seen = use_backend(monkeypatch, FakeBackend(PATCHES))
    polished = tmp_path / "deferred" / "polished.fi.srt"

    assert polish_run(state, polished) == 0

    assert seen == [("claude", "claude-sonnet-5-5", "medium")]
    assert polished.exists()


def test_the_model_and_effort_are_passed_through(
    pipeline: list[list[str]], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    state, _ = phase_one(tmp_path)
    seen = use_backend(monkeypatch, FakeBackend([]))

    code = trans_cli.main(
        ["--polish", str(state), "--output", str(tmp_path / "out.srt"),
         "--proofread-backend", "claude", "--proofread-model", "claude-opus-5-5",
         "--proofread-thinking", "high"]
    )  # fmt: skip

    assert code == 0
    assert seen == [("claude", "claude-opus-5-5", "high")]


def test_no_claude_key_exits_one_with_a_report(
    pipeline: list[list[str]], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    state, _ = phase_one(tmp_path)
    for name in ("CLAUDE_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    polished = tmp_path / "deferred" / "polished.fi.srt"

    assert polish_run(state, polished) == 1

    assert not polished.exists()
    report = json.loads((tmp_path / "deferred" / "polished.fi.srt.proofread.json").read_text())
    assert report["status"] == "error"
    assert report["model"] == "claude-sonnet-5-5"


@pytest.mark.parametrize("content", ["not json", '{"version": 2, "cues": []}', '{"version": 1}'])
def test_a_bad_state_exits_one_with_a_report(
    content: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = tmp_path / "state.json"
    state.write_text(content, encoding="utf-8")
    use_backend(monkeypatch, FakeBackend(PATCHES))
    polished = tmp_path / "polished.fi.srt"

    assert polish_run(state, polished) == 1

    assert not polished.exists()
    report = json.loads((tmp_path / "polished.fi.srt.proofread.json").read_text())
    assert report["status"] == "error"
    assert report["error"]


def test_a_missing_state_exits_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use_backend(monkeypatch, FakeBackend(PATCHES))
    assert polish_run(tmp_path / "absent.json", tmp_path / "out.srt") == 1


# --- the state file -----------------------------------------------------------


def test_the_state_round_trips_dialogue_italics_and_attention(tmp_path: Path) -> None:
    path = tmp_path / "m.srt"
    path.write_text(SOURCE, encoding="utf-8")
    sub = SrtFile(str(path), keep_italics=True)
    sub.subtitles[0].content = "Näin hänen lähtevän penkiltä."
    sub.subtitles[1].content = "–Oletko varma?////–Aivan varma."
    sub.subtitles[2].content = "<i>Hän otti laukun mukaansa.</i>"
    sub.attention = {2: "dialogue_lines", 4: "untranslated"}
    layout = Layout(wrap_limit=42, use_cps=True, target_cps=15.0, external_fixer=False)

    state_path = tmp_path / "state.json"
    polish.write_state(sub, str(state_path), "en", "fi", layout)
    state = polish.load_state(str(state_path))

    assert [cue.content for cue in state.cues] == [cue.content for cue in sub.subtitles]
    assert [(cue.index, cue.start, cue.end) for cue in state.cues] == [
        (cue.index, cue.start, cue.end) for cue in sub.subtitles
    ]
    assert state.sources == sub.raw_contents
    assert state.attention == {2: "dialogue_lines", 4: "untranslated"}
    assert state.layout == layout
    assert (state.source_lang, state.target_lang) == ("en", "fi")
    assert state.input_path == str(path)


def test_a_state_that_cannot_be_written_does_not_fail_the_translation(
    pipeline: list[list[str]], tmp_path: Path
) -> None:
    source = source_in(tmp_path / "run")
    state = tmp_path / "missing-dir" / "state.json"

    code = trans_cli.main(["-s", "en", "--defer-proofread", str(state), str(source)])

    assert code == 0
    assert (tmp_path / "run" / "tt1.fi.srt").exists()
    assert not state.exists()
