"""The last steps of a translation: wrap lines, save, run fix-finnish-subs.

Shared by the translation run and by the deferred proof-read, which finishes a
reviewed translation exactly as the inline run would have.
"""

import argparse
import logging
from dataclasses import asdict, dataclass
from typing import Any, Self

from .ass_file import AssFile
from .srt_file import SrtFile

LOG = logging.getLogger("srtranslator")

#: Arguments for sisusub's fix-finnish-subs, the same house style exsubs uses.
#: Its own AI review stays off: the Gemini proof-read has already run.
FIXER_ARGS = ["--no-ai-review", "--width-limit", "42", "--max-cps", "17", "--cps-target", "15"]


def is_finnish(lang: str) -> bool:
    return (lang or "").strip().lower().split("-")[0] in ("fi", "fin", "finnish")


@dataclass
class Layout:
    """How the finished subtitle is laid out, from the srtranslator flags."""

    wrap_limit: int = 50
    use_cps: bool = False
    target_cps: float = 17.0
    max_lines: int = 2
    validate: bool = False
    check_formality: bool = True
    external_fixer: bool = True

    @classmethod
    def from_args(cls, args: argparse.Namespace) -> Self:
        return cls(
            wrap_limit=args.wrap_limit,
            use_cps=args.use_cps,
            target_cps=args.target_cps,
            max_lines=args.max_lines,
            validate=args.validate,
            check_formality=not args.no_formality_check,
            external_fixer=not args.no_external_fixer,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def finish(
    sub: AssFile | SrtFile,
    dest_lang: str,
    path: str,
    layout: Layout,
    *,
    report_for: str | None = None,
) -> bool:
    """Wrap the cues, save them to ``path`` and fix a Finnish result in place.

    The fixer's report is named after ``report_for`` when given, else ``path``.

    Returns False only when fix-finnish-subs ran and failed. The file is saved
    either way; a fixer that is not installed is skipped with a warning.
    """
    # Use postprocess API for SrtFile, fallback to wrap_lines for AssFile
    if isinstance(sub, SrtFile):
        result = sub.postprocess(
            target_language=dest_lang,
            use_cps_wrapping=layout.use_cps,
            target_cps=layout.target_cps,
            line_wrap_limit=layout.wrap_limit,
            max_lines=layout.max_lines,
            validate_output=layout.validate,
            check_formality=layout.check_formality,
        )

        # Print warnings if validation was requested
        if layout.validate and result["warnings"]:
            sub.print_warnings(
                target_cps=layout.target_cps,
                check_formality=layout.check_formality,
                target_language=dest_lang,
            )
    else:
        sub.wrap_lines(layout.wrap_limit)

    sub.save(path)
    LOG.info("Translation completed. Saved to %s", path)

    # Run fix-finnish-subs on a Finnish translation (unless disabled). Its
    # rules are Finnish rules, so it never touches another language.
    if not layout.external_fixer or not isinstance(sub, SrtFile) or not is_finnish(dest_lang):
        return True

    fixer_result = sub.run_external_fixer(
        path,
        command="fix-finnish-subs",
        args=[*FIXER_ARGS, "--report", f"{report_for or path}.fixer-report.txt"],
    )
    if fixer_result["success"]:
        LOG.info("fix-finnish-subs completed successfully")
        if fixer_result.get("stdout"):
            LOG.debug("fix-finnish-subs output: %s", fixer_result["stdout"])
        return True
    if "not found" in fixer_result.get("error", ""):
        LOG.warning("fix-finnish-subs command not found. Skipping post-processing.")
        return True

    LOG.error("fix-finnish-subs failed with exit code %d", fixer_result.get("returncode", -1))
    if fixer_result.get("stderr"):
        LOG.error("Error output: %s", fixer_result["stderr"])
    LOG.warning("Translation was saved but post-processing failed")
    return False
