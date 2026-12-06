"""Tests for the offline subtitle evaluation scorer (srtranslator.evaluate)."""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from datetime import timedelta
from pathlib import Path

import pytest

from srtranslator import evaluate
from srtranslator.srt_file import UNTRANSLATED_MIN_LETTERS


def _write_srt(path: Path, body: str) -> Path:
    path.write_text(textwrap.dedent(body).strip() + "\n", encoding="utf-8")
    return path


def test_load_cues_decodes_cp1252_and_keeps_empty_and_original_indices(tmp_path: Path) -> None:
    srt_path = tmp_path / "cp1252.srt"
    content = (
        "10\n00:00:01,000 --> 00:00:03,000\n\n\n"
        "25\n00:00:04,000 --> 00:00:06,000\nPäivää ja yötä!\n"
    )
    srt_path.write_bytes(content.encode("cp1252"))

    cues = evaluate.load_cues(srt_path)

    assert [cue.index for cue in cues] == [10, 25]
    assert cues[0].content == ""
    assert cues[1].content == "Päivää ja yötä!"


def test_cue_count_match_and_mismatch(tmp_path: Path) -> None:
    src_3 = _write_srt(
        tmp_path / "src3.srt",
        """
        1
        00:00:01,000 --> 00:00:03,000
        First line here for testing.

        2
        00:00:04,000 --> 00:00:06,000
        Second line here for testing.

        3
        00:00:07,000 --> 00:00:09,000
        Third line here for testing.
        """,
    )
    cand_3 = _write_srt(
        tmp_path / "cand3.srt",
        """
        1
        00:00:01,000 --> 00:00:03,000
        Ensimmäinen rivi testiin.

        2
        00:00:04,000 --> 00:00:06,000
        Toinen rivi testiin.

        3
        00:00:07,000 --> 00:00:09,000
        Kolmas rivi testiin.
        """,
    )
    cand_2 = _write_srt(
        tmp_path / "cand2.srt",
        """
        1
        00:00:01,000 --> 00:00:03,000
        Ensimmäinen rivi testiin.

        2
        00:00:04,000 --> 00:00:06,000
        Toinen rivi testiin.
        """,
    )
    cand_4 = _write_srt(
        tmp_path / "cand4.srt",
        """
        1
        00:00:01,000 --> 00:00:03,000
        Ensimmäinen rivi testiin.

        2
        00:00:04,000 --> 00:00:06,000
        Toinen rivi testiin.

        3
        00:00:07,000 --> 00:00:09,000
        Kolmas rivi testiin.

        99
        00:00:10,000 --> 00:00:12,000
        """,
    )

    matched = evaluate.evaluate(evaluate.load_cues(src_3), evaluate.load_cues(cand_3))
    assert matched["source_cues"] == 3
    assert matched["candidate_cues"] == 3
    assert matched["cue_count_match"] is True

    shorter_cand = evaluate.evaluate(evaluate.load_cues(src_3), evaluate.load_cues(cand_2))
    assert shorter_cand["source_cues"] == 3
    assert shorter_cand["candidate_cues"] == 2
    assert shorter_cand["cue_count_match"] is False

    longer_cand = evaluate.evaluate(evaluate.load_cues(src_3), evaluate.load_cues(cand_4))
    assert longer_cand["source_cues"] == 3
    assert longer_cand["candidate_cues"] == 4
    assert longer_cand["cue_count_match"] is False
    # Candidate-only checks still evaluate extra candidate cues beyond source length.
    assert longer_cand["empty"] == {"count": 1, "cues": [99]}


def test_empty_cues_detects_blank_whitespace_and_tag_only(tmp_path: Path) -> None:
    src = _write_srt(
        tmp_path / "src.srt",
        """
        1
        00:00:01,000 --> 00:00:02,000
        One

        2
        00:00:03,000 --> 00:00:04,000
        Two

        3
        00:00:05,000 --> 00:00:06,000
        Three

        4
        00:00:07,000 --> 00:00:08,000
        Four
        """,
    )
    cand = _write_srt(
        tmp_path / "cand.srt",
        """
        10
        00:00:01,000 --> 00:00:02,000


        11
        00:00:03,000 --> 00:00:04,000
        <i>   </i>

        12
        00:00:05,000 --> 00:00:06,000
        {\\an8}

        13
        00:00:07,000 --> 00:00:08,000
        <i>Selvä.</i>
        """,
    )

    result = evaluate.evaluate(evaluate.load_cues(src), evaluate.load_cues(cand))
    assert result["empty"] == {"count": 3, "cues": [10, 11, 12]}


def test_untranslated_respects_letter_threshold_and_normalization(tmp_path: Path) -> None:
    assert UNTRANSLATED_MIN_LETTERS == 15
    src = _write_srt(
        tmp_path / "src.srt",
        """
        1
        00:00:01,000 --> 00:00:04,000
        Remember the name
        Copperfield Industries.

        2
        00:00:05,000 --> 00:00:07,000
        OK, Jack.

        3
        00:00:08,000 --> 00:00:11,000
        She left the building early.
        """,
    )
    cand = _write_srt(
        tmp_path / "cand.srt",
        """
        5
        00:00:01,000 --> 00:00:04,000
        <i>remember   the name copperfield industries.</i>

        6
        00:00:05,000 --> 00:00:07,000
        OK, Jack.

        7
        00:00:08,000 --> 00:00:11,000
        Hän lähti rakennuksesta ajoissa.
        """,
    )

    result = evaluate.evaluate(evaluate.load_cues(src), evaluate.load_cues(cand))
    # Cue 6 ("OK, Jack.") has only 6 letters (< 15), so it must not be flagged.
    assert result["untranslated"] == {"count": 1, "cues": [5]}


def test_long_lines_strips_tags_and_checks_42_char_limit(tmp_path: Path) -> None:
    exact_42 = "a" * 42
    over_43 = "b" * 43
    src = _write_srt(
        tmp_path / "src.srt",
        """
        1
        00:00:01,000 --> 00:00:04,000
        First line

        2
        00:00:05,000 --> 00:00:08,000
        Second line
        """,
    )
    cand = _write_srt(
        tmp_path / "cand.srt",
        f"""
        1
        00:00:01,000 --> 00:00:04,000
        <i>{exact_42}</i>

        2
        00:00:05,000 --> 00:00:08,000
        Lyhyt rivi.
        {over_43}
        """,
    )

    result = evaluate.evaluate(evaluate.load_cues(src), evaluate.load_cues(cand))
    assert result["long_lines"] == {"count": 1, "cues": [2]}


def test_too_fast_checks_17_cps_and_nonpositive_durations(tmp_path: Path) -> None:
    exact_34 = "a" * 17 + "\n" + "b" * 17  # 34 visible chars in 2.0s == 17.0 cps
    fast_35 = "c" * 35  # 35 visible chars in 2.0s == 17.5 cps
    src = _write_srt(
        tmp_path / "src.srt",
        """
        1
        00:00:01,000 --> 00:00:03,000
        One

        2
        00:00:04,000 --> 00:00:06,000
        Two

        3
        00:00:07,000 --> 00:00:07,000
        Three

        4
        00:00:10,000 --> 00:00:08,000
        Four

        5
        00:00:12,000 --> 00:00:12,000
        Five
        """,
    )
    cand_text = "\n\n".join(
        [
            f"1\n00:00:01,000 --> 00:00:03,000\n<i>{exact_34}</i>",
            f"2\n00:00:04,000 --> 00:00:06,000\n{fast_35}",
            "3\n00:00:07,000 --> 00:00:07,000\nHei",
            "4\n00:00:10,000 --> 00:00:08,000\nHei",
            "5\n00:00:12,000 --> 00:00:12,000\n<i></i>",
        ]
    )
    cand = tmp_path / "cand.srt"
    cand.write_text(cand_text + "\n", encoding="utf-8")

    result = evaluate.evaluate(evaluate.load_cues(src), evaluate.load_cues(cand))
    assert result["too_fast"] == {"count": 3, "cues": [2, 3, 4]}


def test_broken_dashes_covers_all_three_cases_and_valid_dialogue(tmp_path: Path) -> None:
    src = _write_srt(
        tmp_path / "src.srt",
        """
        1
        00:00:01,000 --> 00:00:03,000
        -Are you sure?
        -Quite sure.

        2
        00:00:04,000 --> 00:00:06,000
        Just narration here.

        3
        00:00:07,000 --> 00:00:09,000
        -Hello.
        -Hi.

        4
        00:00:10,000 --> 00:00:12,000
        -Ready?
        -Always.

        5
        00:00:13,000 --> 00:00:15,000
        Plain narration line.
        """,
    )
    cand = _write_srt(
        tmp_path / "cand.srt",
        """
        1
        00:00:01,000 --> 00:00:03,000
        Oletko varma? Aivan varma.

        2
        00:00:04,000 --> 00:00:06,000
        -Vain kertoja.
        Ilman viivaa.

        3
        00:00:07,000 --> 00:00:09,000
        -Moi.
        –

        4
        00:00:10,000 --> 00:00:12,000
        <i>-Valmis?</i>
        –Aina.

        5
        00:00:13,000 --> 00:00:15,000
        Tavallinen rivi.
        """,
    )

    result = evaluate.evaluate(evaluate.load_cues(src), evaluate.load_cues(cand))
    # 1: source is dialogue, candidate lost dashes.
    # 2: candidate is mixed (one dash line, one non-dash line).
    # 3: candidate has a bare dash line with nothing after it.
    # 4 and 5: valid dialogue (with <i> and en-dash) and valid narration.
    assert result["broken_dashes"] == {"count": 3, "cues": [1, 2, 3]}


def test_formality_mixed_unmixed_and_word_boundaries(tmp_path: Path) -> None:
    src = _write_srt(
        tmp_path / "src.srt",
        """
        1
        00:00:01,000 --> 00:00:02,000
        One

        2
        00:00:03,000 --> 00:00:04,000
        Two

        3
        00:00:05,000 --> 00:00:06,000
        Three
        """,
    )
    mixed_cand = _write_srt(
        tmp_path / "mixed.srt",
        """
        1
        00:00:01,000 --> 00:00:02,000
        Mitä SÄ teet?

        2
        00:00:03,000 --> 00:00:04,000
        Teidän vuoronne.

        3
        00:00:05,000 --> 00:00:06,000
        Sinänsä teatteri ja säteily sunnuntaina.
        """,
    )
    informal_only = _write_srt(
        tmp_path / "informal.srt",
        """
        1
        00:00:01,000 --> 00:00:02,000
        Sinun vuorosi.
        """,
    )
    formal_only = _write_srt(
        tmp_path / "formal.srt",
        """
        1
        00:00:01,000 --> 00:00:02,000
        Teiltä kysytään nyt.
        """,
    )

    src_cues = evaluate.load_cues(src)
    mixed_res = evaluate.evaluate(src_cues, evaluate.load_cues(mixed_cand))
    assert mixed_res["formality"] == {
        "mixed": True,
        "informal": {"count": 1, "cues": [1]},
        "formal": {"count": 1, "cues": [2]},
    }

    inf_res = evaluate.evaluate(src_cues, evaluate.load_cues(informal_only))
    assert inf_res["formality"] == {
        "mixed": False,
        "informal": {"count": 1, "cues": [1]},
        "formal": {"count": 0, "cues": []},
    }

    frm_res = evaluate.evaluate(src_cues, evaluate.load_cues(formal_only))
    assert frm_res["formality"] == {
        "mixed": False,
        "informal": {"count": 0, "cues": []},
        "formal": {"count": 1, "cues": [1]},
    }


def test_chrf_identical_disjoint_short_absent_and_hand_computed_partial(tmp_path: Path) -> None:
    src = _write_srt(
        tmp_path / "src.srt",
        """
        1
        00:00:01,000 --> 00:00:03,000
        Hello world
        """,
    )
    cand_a = _write_srt(
        tmp_path / "cand_a.srt",
        """
        1
        00:00:01,000 --> 00:00:03,000
        <i>Hei maailma</i>
        """,
    )
    ref_same = _write_srt(
        tmp_path / "ref_same.srt",
        """
        1
        00:00:01,000 --> 00:00:01,500
        Hei

        2
        00:00:01,500 --> 00:00:03,000
        maailma
        """,
    )
    ref_disjoint = _write_srt(
        tmp_path / "ref_disjoint.srt",
        """
        1
        00:00:01,000 --> 00:00:03,000
        xyzqwrty
        """,
    )
    cand_short = _write_srt(
        tmp_path / "cand_short.srt",
        """
        1
        00:00:01,000 --> 00:00:02,000
        Hei
        """,
    )
    cand_partial = _write_srt(
        tmp_path / "cand_partial.srt",
        """
        1
        00:00:01,000 --> 00:00:03,000
        <i>abc def</i>
        """,
    )
    ref_partial = _write_srt(
        tmp_path / "ref_partial.srt",
        """
        1
        00:00:01,000 --> 00:00:03,000
        abc defg
        """,
    )

    src_cues = evaluate.load_cues(src)
    assert evaluate.evaluate(src_cues, evaluate.load_cues(cand_a))["chrf"] is None
    assert (
        evaluate.evaluate(
            src_cues,
            evaluate.load_cues(cand_a),
            evaluate.load_cues(ref_same),
        )["chrf"]
        == 100.0
    )
    assert (
        evaluate.evaluate(
            src_cues,
            evaluate.load_cues(cand_short),
            evaluate.load_cues(cand_short),
        )["chrf"]
        == 100.0
    )
    assert (
        evaluate.evaluate(
            src_cues,
            evaluate.load_cues(cand_a),
            evaluate.load_cues(ref_disjoint),
        )["chrf"]
        == 0.0
    )

    # Hand computation for cand="<i>abc def</i>" vs ref="abc defg":
    # Tag-stripped, whitespace-removed corpus strings: hyp="abcdef" (len 6), ref="abcdefg" (len 7).
    # For orders n=1..6, every n-gram in hyp occurs once in ref, so:
    #   n=1: n_hyp=6, n_ref=7, match=6 -> P=1, R=6/7
    #   n=2: n_hyp=5, n_ref=6, match=5 -> P=1, R=5/6
    #   n=3: n_hyp=4, n_ref=5, match=4 -> P=1, R=4/5
    #   n=4: n_hyp=3, n_ref=4, match=3 -> P=1, R=3/4
    #   n=5: n_hyp=2, n_ref=3, match=2 -> P=1, R=2/3
    #   n=6: n_hyp=1, n_ref=2, match=1 -> P=1, R=1/2
    # avg_P = 1.0
    # avg_R = (6/7 + 5/6 + 4/5 + 3/4 + 2/3 + 1/2) / 6 = (3702 / 840) / 6 = 617 / 840
    # With beta = 2 (beta^2 = 4):
    # chrF = 100 * (1 + 4) * 1 * (617/840) / (4*1 + 617/840) = 308500 / 3977 = 77.5710... -> 77.57
    partial = evaluate.evaluate(
        src_cues,
        evaluate.load_cues(cand_partial),
        evaluate.load_cues(ref_partial),
    )
    assert partial["chrf"] == 77.57


def test_tsv_format_overlap_flattening_and_blindness(tmp_path: Path) -> None:
    src = _write_srt(
        tmp_path / "source.en.srt",
        """
        1
        00:00:01,000 --> 00:00:04,000
        Line one
        Line two\twith tab
        """,
    )
    cand = _write_srt(
        tmp_path / "secret_deepl_candidate.srt",
        """
        1
        00:00:01,000 --> 00:00:04,000
        <i>"Ensimmäinen"</i>
        Toinen\trivi

        2
        00:00:05,000 --> 00:00:07,000
        Ylimääräinen repliikki
        """,
    )
    ref = _write_srt(
        tmp_path / "reference.fi.srt",
        """
        1
        00:00:00,500 --> 00:00:01,000
        Ei osu rajaan

        2
        00:00:01,000 --> 00:00:02,500
        Eka osa

        3
        00:00:02,500 --> 00:00:05,000
        Toka
        osa

        4
        00:00:08,000 --> 00:00:09,000
        Myöhässä
        """,
    )
    tsv_out = tmp_path / "out" / "blind.tsv"
    no_ref_tsv = tmp_path / "out" / "no_ref.tsv"

    rc = evaluate.main([str(src), str(cand), "--reference", str(ref), "--tsv", str(tsv_out)])
    assert rc == 0

    text = tsv_out.read_text(encoding="utf-8")
    assert "secret_deepl_candidate" not in text
    lines = text.splitlines()
    assert lines[0] == "index\tstart\tend\tsource\tcandidate\treference"
    assert lines[1].split("\t") == [
        "1",
        "00:00:01,000",
        "00:00:04,000",
        "Line one / Line two with tab",
        '"Ensimmäinen" / Toinen rivi',
        "Eka osa Toka / osa",
    ]
    assert lines[2].split("\t") == [
        "2",
        "00:00:05,000",
        "00:00:07,000",
        "",
        "Ylimääräinen repliikki",
        "",
    ]

    assert evaluate.main([str(src), str(cand), "--tsv", str(no_ref_tsv)]) == 0
    no_ref_lines = no_ref_tsv.read_text(encoding="utf-8").splitlines()
    assert no_ref_lines[1].split("\t")[-1] == ""


def test_cli_json_summary_and_module_execution(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = _write_srt(
        tmp_path / "source.srt",
        """
        1
        00:00:01,000 --> 00:00:04,000
        Good morning everyone.
        """,
    )
    cand = _write_srt(
        tmp_path / "candidate.srt",
        """
        1
        00:00:01,000 --> 00:00:04,000
        Hyvää huomenta kaikille.
        """,
    )
    ref = _write_srt(
        tmp_path / "reference.srt",
        """
        1
        00:00:01,000 --> 00:00:04,000
        Hyvää huomenta kaikille.
        """,
    )
    json_out = tmp_path / "report.json"

    rc = evaluate.main([str(src), str(cand), "--json", str(json_out)])
    assert rc == 0
    stdout_no_ref = capsys.readouterr().out
    assert "cues: source=1 candidate=1 (match)" in stdout_no_ref
    assert "empty: 0" in stdout_no_ref
    assert "chrf:" not in stdout_no_ref

    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload == {
        "source_cues": 1,
        "candidate_cues": 1,
        "cue_count_match": True,
        "empty": {"count": 0, "cues": []},
        "untranslated": {"count": 0, "cues": []},
        "long_lines": {"count": 0, "cues": []},
        "too_fast": {"count": 0, "cues": []},
        "broken_dashes": {"count": 0, "cues": []},
        "formality": {
            "mixed": False,
            "informal": {"count": 0, "cues": []},
            "formal": {"count": 0, "cues": []},
        },
        "chrf": None,
    }

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "srtranslator.evaluate",
            str(src),
            str(cand),
            "--reference",
            str(ref),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0
    assert "chrf: 100.00" in proc.stdout


def test_cli_exit_status_on_missing_bad_or_unwritable_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    existing = _write_srt(
        tmp_path / "ok.srt",
        """
        1
        00:00:01,000 --> 00:00:03,000
        Hei maailma.
        """,
    )
    missing = tmp_path / "missing.srt"
    malformed = tmp_path / "bad.srt"
    malformed.write_text("definitely not an srt subtitle file\n", encoding="utf-8")

    assert evaluate.main([str(missing), str(existing)]) == 1
    assert "Error reading subtitle file" in capsys.readouterr().err

    assert evaluate.main([str(existing), str(existing), "--reference", str(missing)]) == 1
    assert "Error reading subtitle file" in capsys.readouterr().err

    assert evaluate.main([str(existing), str(malformed)]) == 1
    assert "Error reading subtitle file" in capsys.readouterr().err

    # Point --json at a directory so writing raises OSError -> exit 1.
    out_dir = tmp_path / "existing_dir"
    out_dir.mkdir()
    assert evaluate.main([str(existing), str(existing), "--json", str(out_dir)]) == 1
    assert "Error writing output file" in capsys.readouterr().err

    with pytest.raises(SystemExit) as exc_info:
        evaluate.main([str(existing)])
    assert exc_info.value.code == 2


def _cues(*texts: str) -> list[evaluate.Subtitle]:
    return [
        evaluate.Subtitle(i, timedelta(seconds=i), timedelta(seconds=i + 1), text)
        for i, text in enumerate(texts, start=1)
    ]


def test_chrf_skips_orders_missing_from_either_text() -> None:
    # sacrebleu counts an order only when both texts have n-grams of it.
    # "a" vs "ab": only order 1 counts, P=1, R=1/2 -> 5 * 0.5 / 4.5 = 55.56.
    assert evaluate.compute_chrf(_cues("a"), _cues("ab")) == 55.56
    # "Hei" vs "Heimo": orders 1-3 count; sacrebleu gives 53.35.
    assert evaluate.compute_chrf(_cues("Hei"), _cues("Heimo")) == 53.35


def test_formality_finds_accusative_and_other_case_forms() -> None:
    informal, formal = evaluate.find_formality(
        _cues("Näin sinut.", "Näin teidät.", "Onko sinulla aikaa?", "Teillä on vieraita.")
    )
    assert informal == [1, 3]
    assert formal == [2, 4]
