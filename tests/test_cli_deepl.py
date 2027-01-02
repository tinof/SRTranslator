"""The deepl-api command line: key source, presets, output path, Finnish fixer."""

import json
from pathlib import Path
from typing import Any, ClassVar

import pytest

from srtranslator import __main__ as cli
from srtranslator import trans_cli
from srtranslator.ass_file import AssFile
from srtranslator.presets import INSTRUCTION_PRESETS, instruction_preset
from srtranslator.srt_file import SrtFile

SOURCE = """1
00:00:00,000 --> 00:00:02,000
Hello there.

2
00:00:03,000 --> 00:00:05,000
How are you?
"""


class CapturingTranslator:
    """Stands in for DeeplApi and records what main() built it with."""

    built: ClassVar[dict[str, Any]] = {}
    max_char = 5000
    max_items = 50

    def __init__(self, **kwargs: Any) -> None:
        CapturingTranslator.built = kwargs

    def translate(
        self,
        text: str | list[str],
        source_language: str,
        destination_language: str,
        context: str | None = None,
    ) -> str | list[str]:
        if isinstance(text, list):
            return [f"FI:{line}" for line in text]
        return f"FI:{text}"

    def quit(self) -> None:
        pass


@pytest.fixture
def source_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "movie.srt"
    path.write_text(SOURCE, encoding="utf-8")
    monkeypatch.setitem(cli.BUILTIN_TRANSLATORS, "deepl-api", CapturingTranslator)
    return path


@pytest.fixture
def fixer_calls(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    calls = []

    def fake_fixer(
        self: SrtFile,
        filepath: str,
        command: str = "fix-finnish-subs",
        args: list[str] | None = None,
    ) -> dict[str, Any]:
        calls.append([command, filepath, *(args or [])])
        return {"success": True, "stdout": "", "stderr": "", "returncode": 0}

    monkeypatch.setattr(cli.SrtFile, "run_external_fixer", fake_fixer)
    return calls


def run(source_file: Path, *extra: str) -> int:
    return cli.main(
        [str(source_file), "-t", "deepl-api", "--no-proofread", "-i", "en", "-o", "fi", *extra]
    )


def test_key_comes_from_the_environment(
    source_file: Path, fixer_calls: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "env-key")
    assert run(source_file) == 0
    assert CapturingTranslator.built["api_key"] == "env-key"


def test_missing_key_is_an_error(source_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEEPL_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        run(source_file)


def test_preset_and_extra_instructions_are_combined(
    source_file: Path, fixer_calls: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    assert run(source_file, "--instruction-preset", "fi", "--instruction", "Extra rule") == 0
    assert CapturingTranslator.built["custom_instructions"] == [
        *INSTRUCTION_PRESETS["fi"],
        "Extra rule",
    ]


def test_glossary_id_is_passed_through(
    source_file: Path, fixer_calls: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    assert run(source_file, "--glossary-id", "g-123") == 0
    assert CapturingTranslator.built["glossary_id"] == "g-123"


def test_tag_handling_version_is_passed_through(
    source_file: Path, fixer_calls: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    assert run(source_file, "--tag-handling-version", "v2") == 0
    assert CapturingTranslator.built["tag_handling_version"] == "v2"


def test_tag_handling_version_is_omitted_by_default(
    source_file: Path, fixer_calls: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    assert run(source_file) == 0
    assert "tag_handling_version" not in CapturingTranslator.built


def test_style_rule_and_translation_memory_are_passed_through(
    source_file: Path, fixer_calls: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    code = run(
        source_file,
        "--style-rule",
        "sr-123",
        "--translation-memory",
        "tm-456",
        "--translation-memory-threshold",
        "80",
    )
    assert code == 0
    assert CapturingTranslator.built["style_rule"] == "sr-123"
    assert CapturingTranslator.built["translation_memory"] == "tm-456"
    assert CapturingTranslator.built["translation_memory_threshold"] == 80


def test_translation_memory_threshold_zero_is_passed_through(
    source_file: Path, fixer_calls: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    code = run(
        source_file,
        "--translation-memory",
        "tm-456",
        "--translation-memory-threshold",
        "0",
    )
    assert code == 0
    assert CapturingTranslator.built["translation_memory"] == "tm-456"
    assert CapturingTranslator.built["translation_memory_threshold"] == 0


def test_style_rule_and_translation_memory_omitted_by_default(
    source_file: Path, fixer_calls: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    assert run(source_file) == 0
    assert "style_rule" not in CapturingTranslator.built
    assert "translation_memory" not in CapturingTranslator.built
    assert "translation_memory_threshold" not in CapturingTranslator.built


@pytest.mark.parametrize("threshold", ["0", "80"])
def test_translation_memory_threshold_without_memory_exits_2(
    source_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    threshold: str,
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    with pytest.raises(SystemExit) as exc_info:
        run(source_file, "--translation-memory-threshold", threshold)

    assert exc_info.value.code == 2
    assert "--translation-memory" in capsys.readouterr().err


@pytest.mark.parametrize("threshold", ["-1", "101"])
def test_translation_memory_threshold_out_of_range_exits_2(
    source_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    threshold: str,
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    with pytest.raises(SystemExit) as exc_info:
        run(
            source_file,
            "--translation-memory",
            "tm-456",
            "--translation-memory-threshold",
            threshold,
        )

    assert exc_info.value.code == 2
    assert "--translation-memory-threshold" in capsys.readouterr().err


def test_deepl_api_is_the_default_translator(
    source_file: Path, fixer_calls: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    loaded = {}
    real_load = cli.load_subtitle

    def spy_load(filepath: str, **options: Any) -> AssFile | SrtFile:
        loaded.update(options)
        return real_load(filepath, **options)

    monkeypatch.setattr(cli, "load_subtitle", spy_load)

    code = cli.main([str(source_file), "--no-proofread", "-i", "en", "-o", "fi"])

    assert code == 0
    assert CapturingTranslator.built["api_key"] == "k"
    assert CapturingTranslator.built["model_type"] == "quality_optimized"
    assert loaded["keep_italics"] is True


def test_default_translator_needs_a_key(
    source_file: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("DEEPL_API_KEY", raising=False)
    with pytest.raises(SystemExit) as exc_info:
        cli.main([str(source_file), "--no-proofread", "-i", "en", "-o", "fi"])

    assert exc_info.value.code == 2
    assert "DEEPL_API_KEY" in capsys.readouterr().err


@pytest.mark.parametrize(
    "removed",
    [
        ["-t", "deepl-scrap"],
        ["-t", "translatepy"],
        ["-t", "pydeeplx"],
        ["-s"],
        ["--show-browser"],
        ["--proxies"],
    ],
)
def test_removed_translators_and_flags_are_rejected(
    source_file: Path, monkeypatch: pytest.MonkeyPatch, removed: list[str]
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    with pytest.raises(SystemExit) as exc_info:
        cli.main([str(source_file), *removed])

    assert exc_info.value.code == 2


def test_output_path_and_finnish_fixer(
    source_file: Path, fixer_calls: list[list[str]], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    out = tmp_path / "movie.fi.srt"
    assert run(source_file, "--output", str(out)) == 0

    assert "FI:Hello there." in out.read_text(encoding="utf-8")
    assert fixer_calls == [
        [
            "fix-finnish-subs",
            str(out),
            *cli.FIXER_ARGS,
            "--report",
            f"{out}.fixer-report.txt",
        ]
    ]
    assert "--no-ai-review" in cli.FIXER_ARGS


def test_fixer_skipped_for_other_languages(
    source_file: Path, fixer_calls: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    code = cli.main([str(source_file), "-t", "deepl-api", "--no-proofread", "-i", "en", "-o", "sv"])
    assert code == 0
    assert fixer_calls == []


def test_presets_fit_deepl_limits() -> None:
    for name, instructions in INSTRUCTION_PRESETS.items():
        assert 0 < len(instructions) <= 10, name
        assert all(len(text) <= 300 for text in instructions), name


def test_unknown_preset_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown instruction preset"):
        instruction_preset("xx")


# --- srtranslator-trans ------------------------------------------------------


@pytest.mark.parametrize(
    ("given", "expected"),
    [("en", "en"), ("sq", "sq"), ("pt", "pt"), ("pt-br", "pt"), ("no", "nb"),
     ("Norwegian", "nb"), ("yue", "yue"), ("ckb", "ckb"), ("auto", "auto"), ("xx", "auto")],
)  # fmt: skip
def test_source_language_codes(given: str, expected: str) -> None:
    assert trans_cli.get_source_language_code(given) == expected


def test_plex_output_name(tmp_path: Path) -> None:
    assert trans_cli.build_plex_output_path(tmp_path / "tt1.src.srt", "fi").name == "tt1.fi.srt"
    assert trans_cli.build_plex_output_path(tmp_path / "Show.S01E02.en.srt", "fi").name == (
        "Show.S01E02.fi.srt"
    )


def test_trans_runs_the_full_pipeline_without_the_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "tt1.src.srt"
    source.write_text(SOURCE, encoding="utf-8")
    (tmp_path / "tt1.src.srt.tmp").write_text("stale", encoding="utf-8")
    monkeypatch.setenv("DEEPL_API_KEY", "secret-key")
    seen = []

    def fake_main(argv: list[str]) -> int:
        seen.append(argv)
        out = argv[argv.index("--output") + 1]
        Path(out).write_text(SOURCE, encoding="utf-8")
        return 0

    monkeypatch.setattr(trans_cli.srtranslator_cli, "main", fake_main)

    assert trans_cli.main(["-s", "sq", str(source)]) == 0

    argv = seen[0]
    assert "secret-key" not in argv
    assert "--auth" not in argv
    for flag in ("--filter-sdh", "--merge-fragments"):
        assert flag in argv
    assert argv[argv.index("--src-lang") + 1] == "sq"
    assert argv[argv.index("--instruction-preset") + 1] == "fi"
    assert argv[argv.index("--output") + 1] == str(tmp_path / "tt1.fi.srt")
    assert not (tmp_path / "tt1.src.srt.tmp").exists()


def test_trans_passes_v3_source_language(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "tt1.src.srt"
    source.write_text(SOURCE, encoding="utf-8")
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    seen = []
    _fake_pipeline(monkeypatch, seen)

    assert trans_cli.main(["-s", "yue", str(source)]) == 0

    argv = seen[0]
    assert "--src-lang" in argv
    assert argv[argv.index("--src-lang") + 1] == "yue"
    assert capsys.readouterr().err == ""


def test_trans_needs_the_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEEPL_API_KEY", raising=False)
    assert trans_cli.main([str(tmp_path / "x.srt")]) == 1


def test_trans_reports_a_failed_translation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "a.srt"
    source.write_text(SOURCE, encoding="utf-8")
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    monkeypatch.setattr(trans_cli.srtranslator_cli, "main", lambda argv: 1)
    assert trans_cli.main([str(source)]) == 1


def test_regional_finnish_runs_the_fixer() -> None:
    assert cli.is_finnish("fi-FI")
    assert cli.is_finnish("FI")
    assert not cli.is_finnish("sv")


def test_regional_target_file_name_is_lower_case(tmp_path: Path) -> None:
    out = trans_cli.build_plex_output_path(tmp_path / "tt1.src.srt", "pt-PT")
    assert out.name == "tt1.pt-pt.srt"


# --- Codex review regressions -------------------------------------------------


def _fake_pipeline(monkeypatch: pytest.MonkeyPatch, seen: list[list[str]]) -> None:
    def fake_main(argv: list[str]) -> int:
        seen.append(argv)
        out = argv[argv.index("--output") + 1]
        Path(out).write_text(SOURCE, encoding="utf-8")
        return 0

    monkeypatch.setattr(trans_cli.srtranslator_cli, "main", fake_main)


def test_mkv_extraction_never_touches_an_existing_srt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mkv = tmp_path / "movie.mkv"
    mkv.write_bytes(b"")
    existing = tmp_path / "movie.srt"
    existing.write_text("keep me", encoding="utf-8")
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    seen = []
    _fake_pipeline(monkeypatch, seen)

    def fake_extract(mkv_file: Path, output_srt: Path, source_lang: str = "en") -> str:
        assert output_srt != existing
        output_srt.write_text(SOURCE, encoding="utf-8")
        return "en"

    monkeypatch.setattr(trans_cli, "extract_subtitle_from_mkv", fake_extract)

    assert trans_cli.main([str(mkv)]) == 0
    assert existing.read_text(encoding="utf-8") == "keep me"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["movie.fi.srt", "movie.mkv", "movie.srt"]


def test_mkv_uses_the_source_language_sidecar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mkv = tmp_path / "movie.mkv"
    mkv.write_bytes(b"")
    (tmp_path / "movie.en.srt").write_text(SOURCE, encoding="utf-8")
    (tmp_path / "movie.sv.srt").write_text(SOURCE, encoding="utf-8")
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    seen = []
    _fake_pipeline(monkeypatch, seen)

    assert trans_cli.main(["-s", "sv", str(mkv)]) == 0
    argv = seen[0]
    assert argv[0] == str(tmp_path / "movie.sv.srt")
    assert argv[argv.index("--src-lang") + 1] == "sv"


def test_extracted_track_language_overrides_the_requested_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mkv = tmp_path / "movie.mkv"
    mkv.write_bytes(b"")
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    seen = []
    _fake_pipeline(monkeypatch, seen)

    def fake_extract(mkv_file: Path, output_srt: Path, source_lang: str = "en") -> str:
        output_srt.write_text(SOURCE, encoding="utf-8")
        return "de"  # no Swedish track; the German one was used

    monkeypatch.setattr(trans_cli, "extract_subtitle_from_mkv", fake_extract)

    assert trans_cli.main(["-s", "sv", str(mkv)]) == 0
    assert seen[0][seen[0].index("--src-lang") + 1] == "de"


@pytest.mark.parametrize(
    ("tag", "expected"),
    [("eng", "en"), ("swe", "sv"), ("nob", "nb"), ("und", "auto"), ("", "auto")],
)
def test_track_source_language(tag: str, expected: str) -> None:
    assert trans_cli.track_source_language(tag) == expected


def test_batch_takes_source_language_sidecars(tmp_path: Path) -> None:
    names = ["A.S01E01.en.srt", "A.S01E02.srt", "A.S01E02.fi.srt", "A.S01E03.sv.srt",
             "A.S01E04.srt", "A.S01E04.en.srt"]  # fmt: skip
    files = [tmp_path / n for n in names]
    chosen = [p.name for p in trans_cli.batch_sources(files, "en", "fi")]
    assert chosen == ["A.S01E01.en.srt", "A.S01E02.srt", "A.S01E04.srt"]


def test_required_proofread_that_cannot_run_exits_non_zero(
    source_file: Path, fixer_calls: list[list[str]], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    monkeypatch.setattr(cli, "run_pipeline_proofread", lambda args, sub, dest: False)
    out = tmp_path / "movie.fi.srt"

    code = cli.main(
        [str(source_file), "-t", "deepl-api", "--proofread", "-i", "en", "-o", "fi",
         "--output", str(out)]
    )  # fmt: skip

    assert code == 3
    assert out.exists()  # the paid translation is still saved


def test_batch_reads_three_letter_and_non_language_suffixes(tmp_path: Path) -> None:
    names = ["A.S01E01.eng.srt", "tt1.src.srt", "A.S01E02.fin.srt", "A.S01E03.swe.srt"]
    files = [tmp_path / n for n in names]
    chosen = sorted(p.name for p in trans_cli.batch_sources(files, "en", "fi"))
    assert chosen == ["A.S01E01.eng.srt", "tt1.src.srt"]


# --- deferred proof-reading ---------------------------------------------------


def test_defer_proofread_writes_the_state_runs_the_fixer_and_never_reviews(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fixer_calls: list[list[str]]
) -> None:
    source = tmp_path / "tt1.src.srt"
    source.write_text(SOURCE, encoding="utf-8")
    state = tmp_path / "tt1.state.json"
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    # Credentials that would turn the review on by themselves.
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setitem(cli.BUILTIN_TRANSLATORS, "deepl-api", CapturingTranslator)
    monkeypatch.setattr(
        cli, "build_proofread_backend", lambda *a, **k: pytest.fail("no review in phase 1")
    )

    assert trans_cli.main(["-s", "en", "--defer-proofread", str(state), str(source)]) == 0

    out = tmp_path / "tt1.fi.srt"
    assert "FI:Hello there." in out.read_text(encoding="utf-8")
    assert [call[1] for call in fixer_calls] == [str(out)]
    assert not (tmp_path / "tt1.fi.srt.proofread.json").exists()
    payload = json.loads(state.read_text(encoding="utf-8"))
    assert payload["version"] == 1
    assert [cue["content"] for cue in payload["cues"]] == ["FI:Hello there.", "FI:How are you?"]


def test_defer_proofread_adds_the_state_flags_and_nothing_else_changes(tmp_path: Path) -> None:
    plain = trans_cli.build_srtranslator_argv(tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi")
    deferred = trans_cli.build_srtranslator_argv(
        tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi", state_path=tmp_path / "s.json"
    )

    assert "--proofread-state" not in plain
    assert "--no-proofread" not in plain
    assert deferred == [*plain, "--no-proofread", "--proofread-state", str(tmp_path / "s.json")]


def test_defer_proofread_needs_a_single_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    with pytest.raises(SystemExit):
        trans_cli.main(["--defer-proofread", str(tmp_path / "s.json")])


def test_polish_runs_without_the_deepl_key(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("DEEPL_API_KEY", raising=False)
    seen = []

    def fake_polish(
        state: str, output: str, *, backend_name: str, model: str | None, thinking: str | None
    ) -> int:
        seen.append((state, output, backend_name, model, thinking))
        return 0

    monkeypatch.setattr(trans_cli.polish, "run_polish", fake_polish)

    code = trans_cli.main(
        ["--polish", "s.json", "--output", "o.srt", "--proofread-backend", "claude"]
    )

    assert code == 0
    assert seen == [("s.json", "o.srt", "claude", None, None)]


def test_polish_exit_status_is_passed_through(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(trans_cli.polish, "run_polish", lambda *a, **k: 1)
    assert trans_cli.main(["--polish", "s.json", "--output", "o.srt"]) == 1


@pytest.mark.parametrize(
    "argv",
    [
        ["--polish", "s.json"],  # no --output
        ["--polish", "s.json", "--output", "o.srt", "movie.srt"],  # an input file too
        ["--output", "o.srt", "movie.srt"],  # --output without --polish
        ["--proofread-backend", "claude", "movie.srt"],  # review flags without --polish
    ],
)
def test_polish_flags_are_checked(argv: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPL_API_KEY", "k")
    with pytest.raises(SystemExit):
        trans_cli.main(argv)


# --- SRTRANSLATOR_CONTEXT -----------------------------------------------------


def test_context_env_is_appended_to_argv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SRTRANSLATOR_CONTEXT", raising=False)
    without_context = trans_cli.build_srtranslator_argv(
        tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi"
    )
    text = "TV series: Example | Season 1, Episode 2 | Genre: Drama"
    monkeypatch.setenv("SRTRANSLATOR_CONTEXT", f"  {text}  ")

    with_context = trans_cli.build_srtranslator_argv(
        tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi"
    )

    assert not any(arg.startswith("--context") for arg in without_context)
    assert with_context == [*without_context, f"--context={text}"]


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_context_env_leaves_argv_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, blank: str
) -> None:
    monkeypatch.delenv("SRTRANSLATOR_CONTEXT", raising=False)
    without_context = trans_cli.build_srtranslator_argv(
        tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi"
    )
    monkeypatch.setenv("SRTRANSLATOR_CONTEXT", blank)

    argv = trans_cli.build_srtranslator_argv(tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi")

    assert not any(arg.startswith("--context") for arg in argv)
    assert argv == without_context


def test_overlong_context_env_is_truncated_to_max_chars(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = ("a" * 1999) + "Z" + ("b" * 500)
    assert len(raw) == 2500
    monkeypatch.setenv("SRTRANSLATOR_CONTEXT", raw)

    argv = trans_cli.build_srtranslator_argv(tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi")

    passed = cli.build_parser().parse_args(argv).context
    assert trans_cli.MAX_CONTEXT_CHARS == 2000
    assert len(passed) == 2000
    assert passed == raw[:2000]


def test_deferred_proofread_argv_carries_context_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = "TV series: Example | Season 1, Episode 2"
    monkeypatch.setenv("SRTRANSLATOR_CONTEXT", text)
    state = tmp_path / "s.json"

    argv = trans_cli.build_srtranslator_argv(
        tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi", state_path=state
    )

    assert f"--context={text}" in argv
    state_idx = argv.index("--proofread-state")
    assert argv[state_idx + 1] == str(state)
    assert "--no-proofread" in argv


@pytest.mark.parametrize("value", ["-Dune", "--help", "-v"])
def test_dash_led_context_env_parses_as_the_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("SRTRANSLATOR_CONTEXT", value)

    argv = trans_cli.build_srtranslator_argv(tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi")

    assert cli.build_parser().parse_args(argv).context == value


# --- DEEPL_STYLE_RULE / DEEPL_TRANSLATION_MEMORY -----------------------------


def test_style_rule_and_tm_env_are_appended_to_argv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SRTRANSLATOR_CONTEXT", raising=False)
    monkeypatch.delenv("DEEPL_STYLE_RULE", raising=False)
    monkeypatch.delenv("DEEPL_TRANSLATION_MEMORY", raising=False)
    baseline = trans_cli.build_srtranslator_argv(
        tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi"
    )

    monkeypatch.setenv("DEEPL_STYLE_RULE", "  sr-123  ")
    monkeypatch.setenv("DEEPL_TRANSLATION_MEMORY", "  tm-456  ")
    argv = trans_cli.build_srtranslator_argv(tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi")

    assert not any(arg.startswith("--style-rule") for arg in baseline)
    assert not any(arg.startswith("--translation-memory") for arg in baseline)
    assert argv == [*baseline, "--style-rule=sr-123", "--translation-memory=tm-456"]

    parsed = cli.build_parser().parse_args(argv)
    assert parsed.style_rule == "sr-123"
    assert parsed.translation_memory == "tm-456"
    assert parsed.translation_memory_threshold is None


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_style_rule_and_tm_env_leave_argv_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, blank: str
) -> None:
    monkeypatch.delenv("SRTRANSLATOR_CONTEXT", raising=False)
    monkeypatch.delenv("DEEPL_STYLE_RULE", raising=False)
    monkeypatch.delenv("DEEPL_TRANSLATION_MEMORY", raising=False)
    baseline = trans_cli.build_srtranslator_argv(
        tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi"
    )

    monkeypatch.setenv("DEEPL_STYLE_RULE", blank)
    monkeypatch.setenv("DEEPL_TRANSLATION_MEMORY", blank)
    argv = trans_cli.build_srtranslator_argv(tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi")

    assert argv == baseline


def test_dash_led_style_rule_and_tm_env_parse_as_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPL_STYLE_RULE", "-sr-1")
    monkeypatch.setenv("DEEPL_TRANSLATION_MEMORY", "-tm-2")

    argv = trans_cli.build_srtranslator_argv(tmp_path / "a.srt", tmp_path / "a.fi.srt", "en", "fi")
    parsed = cli.build_parser().parse_args(argv)

    assert parsed.style_rule == "-sr-1"
    assert parsed.translation_memory == "-tm-2"
