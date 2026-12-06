"""Offline quality scorer and blind-reading TSV exporter for translated subtitles."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import srt
from srt import Subtitle

from .preprocess import decode_subtitle_bytes, strip_tags
from .proofread.document import DIALOGUE_DASHES, is_dialogue_text
from .srt_file import UNTRANSLATED_MIN_LETTERS

MAX_LINE_CHARS = 42
MAX_CPS = 17.0
CHRF_CHAR_ORDER = 6
CHRF_BETA = 2.0
TSV_HEADER = ("index", "start", "end", "source", "candidate", "reference")

# Every case form of "sinä" and "te", plus the common spoken forms of "sinä".
FI_INFORMAL_PATTERNS: tuple[str, ...] = tuple(
    rf"\b{form}\b"
    for form in (
        "sinä",
        "sinun",
        "sinut",
        "sinua",
        "sinussa",
        "sinusta",
        "sinuun",
        "sinulla",
        "sinulta",
        "sinulle",
        "sinuna",
        "sä",
        "sun",
        "sut",
        "sua",
        "sussa",
        "susta",
        "suhun",
        "sulla",
        "sulta",
        "sulle",
    )
)

FI_FORMAL_PATTERNS: tuple[str, ...] = tuple(
    rf"\b{form}\b"
    for form in (
        "te",
        "teidän",
        "teidät",
        "teitä",
        "teissä",
        "teistä",
        "teihin",
        "teillä",
        "teiltä",
        "teille",
        "teinä",
    )
)

_INFORMAL_RE = re.compile("|".join(FI_INFORMAL_PATTERNS), re.IGNORECASE)
_FORMAL_RE = re.compile("|".join(FI_FORMAL_PATTERNS), re.IGNORECASE)


def load_cues(path: str | Path) -> list[Subtitle]:
    """Read and parse an SRT file while preserving all cues and original indices."""
    raw = Path(path).read_bytes()
    text = decode_subtitle_bytes(raw)
    return list(srt.parse(text))


def find_empty(candidate: Sequence[Subtitle]) -> list[int]:
    """Return indices of candidate cues that have no visible text after tag stripping."""
    return [cue.index for cue in candidate if not strip_tags(cue.content).strip()]


def _normalize_for_compare(text: str) -> str:
    return " ".join(strip_tags(text).split()).casefold()


def find_untranslated(source: Sequence[Subtitle], candidate: Sequence[Subtitle]) -> list[int]:
    """Return candidate cue indices whose normalized text equals the paired source cue."""
    flagged: list[int] = []
    for src, cand in zip(source, candidate, strict=False):
        cand_norm = _normalize_for_compare(cand.content)
        src_norm = _normalize_for_compare(src.content)
        if (
            cand_norm == src_norm
            and sum(ch.isalpha() for ch in cand_norm) >= UNTRANSLATED_MIN_LETTERS
        ):
            flagged.append(cand.index)
    return flagged


def find_long_lines(
    candidate: Sequence[Subtitle],
    max_line_chars: int = MAX_LINE_CHARS,
) -> list[int]:
    """Return candidate cue indices having any visible line longer than ``max_line_chars``."""
    flagged: list[int] = []
    for cue in candidate:
        visible = strip_tags(cue.content)
        if any(len(line) > max_line_chars for line in visible.splitlines()):
            flagged.append(cue.index)
    return flagged


def find_too_fast(candidate: Sequence[Subtitle], max_cps: float = MAX_CPS) -> list[int]:
    """Return candidate cue indices exceeding ``max_cps`` characters per second."""
    flagged: list[int] = []
    for cue in candidate:
        visible = strip_tags(cue.content).replace("\r", "").replace("\n", "")
        if not visible.strip():
            continue
        duration = (cue.end - cue.start).total_seconds()
        if duration <= 0 or len(visible) / duration > max_cps:
            flagged.append(cue.index)
    return flagged


def _is_bare_dash(line: str) -> bool:
    stripped = line.strip()
    return (
        stripped.startswith(DIALOGUE_DASHES)
        and not stripped.lstrip("".join(DIALOGUE_DASHES)).strip()
    )


def find_broken_dashes(source: Sequence[Subtitle], candidate: Sequence[Subtitle]) -> list[int]:
    """Return candidate cue indices with broken dialogue dashes."""
    flagged: list[int] = []
    for pos, cand in enumerate(candidate):
        cand_text = strip_tags(cand.content)
        lines = [line for line in cand_text.splitlines() if line.strip()]
        cand_is_dialogue = is_dialogue_text(cand_text)
        src_is_dialogue = pos < len(source) and is_dialogue_text(strip_tags(source[pos].content))

        lost_dialogue = src_is_dialogue and not cand_is_dialogue
        partial_dash = not cand_is_dialogue and any(
            line.lstrip().startswith(DIALOGUE_DASHES) for line in lines
        )
        bare_dash = any(_is_bare_dash(line) for line in lines)

        if lost_dialogue or partial_dash or bare_dash:
            flagged.append(cand.index)
    return flagged


def find_formality(candidate: Sequence[Subtitle]) -> tuple[list[int], list[int]]:
    """Return ``(informal_ids, formal_ids)`` for Finnish sinä/te pronoun occurrences."""
    informal: list[int] = []
    formal: list[int] = []
    for cue in candidate:
        text = strip_tags(cue.content)
        if _INFORMAL_RE.search(text):
            informal.append(cue.index)
        if _FORMAL_RE.search(text):
            formal.append(cue.index)
    return informal, formal


def _char_ngrams(text: str, order: int) -> Counter[str]:
    if len(text) < order:
        return Counter()
    return Counter(text[i : i + order] for i in range(len(text) - order + 1))


def compute_chrf(
    candidate: Sequence[Subtitle],
    reference: Sequence[Subtitle],
    char_order: int = CHRF_CHAR_ORDER,
    beta: float = CHRF_BETA,
) -> float:
    """Compute corpus-level chrF (0..100, rounded to 2 decimals) on tag-stripped text."""
    hyp = "".join("".join(strip_tags(cue.content).split()) for cue in candidate)
    ref = "".join("".join(strip_tags(cue.content).split()) for cue in reference)

    prec_sum = 0.0
    rec_sum = 0.0
    active_orders = 0

    for order in range(1, char_order + 1):
        hyp_counts = _char_ngrams(hyp, order)
        ref_counts = _char_ngrams(ref, order)
        n_hyp = sum(hyp_counts.values())
        n_ref = sum(ref_counts.values())
        if n_hyp == 0 or n_ref == 0:
            continue
        matches = sum(
            min(count, ref_counts[gram]) for gram, count in hyp_counts.items() if gram in ref_counts
        )
        prec_sum += matches / n_hyp
        rec_sum += matches / n_ref
        active_orders += 1

    if active_orders == 0:
        return 0.0

    avg_prec = prec_sum / active_orders
    avg_rec = rec_sum / active_orders
    beta_sq = beta * beta
    denom = beta_sq * avg_prec + avg_rec
    if denom == 0.0:
        return 0.0
    return round(100.0 * (1.0 + beta_sq) * avg_prec * avg_rec / denom, 2)


def evaluate(
    source: Sequence[Subtitle],
    candidate: Sequence[Subtitle],
    reference: Sequence[Subtitle] | None = None,
) -> dict[str, Any]:
    """Score candidate subtitles against source cues and an optional reference."""
    empty_ids = find_empty(candidate)
    untranslated_ids = find_untranslated(source, candidate)
    long_line_ids = find_long_lines(candidate)
    too_fast_ids = find_too_fast(candidate)
    broken_dash_ids = find_broken_dashes(source, candidate)
    informal_ids, formal_ids = find_formality(candidate)

    return {
        "source_cues": len(source),
        "candidate_cues": len(candidate),
        "cue_count_match": len(source) == len(candidate),
        "empty": {"count": len(empty_ids), "cues": empty_ids},
        "untranslated": {"count": len(untranslated_ids), "cues": untranslated_ids},
        "long_lines": {"count": len(long_line_ids), "cues": long_line_ids},
        "too_fast": {"count": len(too_fast_ids), "cues": too_fast_ids},
        "broken_dashes": {"count": len(broken_dash_ids), "cues": broken_dash_ids},
        "formality": {
            "mixed": bool(informal_ids and formal_ids),
            "informal": {"count": len(informal_ids), "cues": informal_ids},
            "formal": {"count": len(formal_ids), "cues": formal_ids},
        },
        "chrf": compute_chrf(candidate, reference) if reference is not None else None,
    }


def _flatten_tsv_field(text: str) -> str:
    cleaned = strip_tags(text).replace("\r\n", "\n").replace("\r", "\n")
    return cleaned.replace("\n", " / ").replace("\t", " ").strip()


def _overlapping_reference(cand: Subtitle, reference: Sequence[Subtitle] | None) -> str:
    if reference is None:
        return ""
    parts = [
        _flatten_tsv_field(ref.content)
        for ref in reference
        if ref.start < cand.end and ref.end > cand.start
    ]
    return " ".join(part for part in parts if part)


def write_tsv(
    source: Sequence[Subtitle],
    candidate: Sequence[Subtitle],
    path: str | Path,
    reference: Sequence[Subtitle] | None = None,
) -> None:
    """Write a blind-reading side-by-side UTF-8 TSV for all candidate cues."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("\t".join(TSV_HEADER) + "\n")
        for pos, cand in enumerate(candidate):
            src_text = _flatten_tsv_field(source[pos].content) if pos < len(source) else ""
            row = (
                str(cand.index),
                srt.timedelta_to_srt_timestamp(cand.start),
                srt.timedelta_to_srt_timestamp(cand.end),
                src_text,
                _flatten_tsv_field(cand.content),
                _overlapping_reference(cand, reference),
            )
            handle.write("\t".join(row) + "\n")


def write_json(report: dict[str, Any], path: str | Path) -> None:
    """Write the evaluation report dictionary as formatted UTF-8 JSON."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def format_summary(report: dict[str, Any]) -> str:
    """Render a compact one-line-per-metric summary for stdout."""
    match_label = "match" if report["cue_count_match"] else "mismatch"
    formality = report["formality"]
    formality_label = "mixed" if formality["mixed"] else "unmixed"
    lines = [
        (
            f"cues: source={report['source_cues']} "
            f"candidate={report['candidate_cues']} ({match_label})"
        ),
        f"empty: {report['empty']['count']}",
        f"untranslated: {report['untranslated']['count']}",
        f"long_lines: {report['long_lines']['count']}",
        f"too_fast: {report['too_fast']['count']}",
        f"broken_dashes: {report['broken_dashes']['count']}",
        (
            f"formality: {formality_label} "
            f"(informal={formality['informal']['count']}, formal={formality['formal']['count']})"
        ),
    ]
    if report["chrf"] is not None:
        lines.append(f"chrf: {report['chrf']:.2f}")
    return "\n".join(lines)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m srtranslator.evaluate",
        description="Score a translated SRT subtitle file against its source and optional reference.",
    )
    parser.add_argument("source", help="Path to the source SRT file.")
    parser.add_argument("candidate", help="Path to the candidate translated SRT file.")
    parser.add_argument("--reference", default=None, help="Optional reference SRT file for chrF.")
    parser.add_argument("--json", dest="json_out", default=None, help="Write JSON report to path.")
    parser.add_argument("--tsv", dest="tsv_out", default=None, help="Write blind TSV to path.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for ``python -m srtranslator.evaluate``."""
    args = _build_parser().parse_args(argv)
    try:
        source_cues = load_cues(args.source)
        candidate_cues = load_cues(args.candidate)
        reference_cues = load_cues(args.reference) if args.reference is not None else None
    except (OSError, srt.SRTParseError) as exc:
        print(f"Error reading subtitle file: {exc}", file=sys.stderr)
        return 1

    report = evaluate(source_cues, candidate_cues, reference_cues)

    try:
        if args.json_out is not None:
            write_json(report, args.json_out)
        if args.tsv_out is not None:
            write_tsv(source_cues, candidate_cues, args.tsv_out, reference=reference_cues)
    except OSError as exc:
        print(f"Error writing output file: {exc}", file=sys.stderr)
        return 1

    print(format_summary(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
