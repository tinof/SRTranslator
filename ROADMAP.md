# SRTranslator Roadmap

This is the single source of truth for open SRTranslator work. Closed steps, measurements and long
evidence are in [`docs/ROADMAP_LOG.md`](docs/ROADMAP_LOG.md).

> **North star:** Finnish subtitles from `srtranslator-trans` that read like professional ones,
> measured on a fixed evaluation set, without breaking the Stremio add-on's interface
> (`-s`/`-l`, exit status, `<name>.<lang>.srt`, `*.proofread.json`).

Status meanings: **Open** has not shipped; **Partial** has useful pieces in place but does not meet
the gate; **Core complete** meets the gate but keeps named follow-up work; **Deferred** is
intentionally not scheduled. Items with no step left move to the log.

**Step format.** Every open step is one line that `/ship:roadmap-next` reads:
`- [<ID>][tags] <step>. Gate: <evidence>.` with an optional `Needs: <ID>[, <ID>]` for a prerequisite
(`Needs: <ID> (code)` also accepts a step that has landed with its gate pending). IDs are
`<item>.<n>` (for example `Q1.2`), assigned once and never reused or renumbered. A new step takes 1 +
the highest number ever used for that item in `ROADMAP.md`, `docs/ROADMAP_LOG.md` and `Roadmap-Step:`
commit trailers. A step without a gate, or with `Gate: TODO(owner)`, waits for the owner.
Steps are shaped for `/ship:roadmap-batch` ("Batch-ready steps" in the format reference): each names
the files it changes, its gate runs unattended, and evidence only the owner can give is its own
`owner` step.

| Tag | Meaning |
|---|---|
| `desk` | Code or doc work; needs nothing |
| `owner` | Needs the owner: a decision, material or a test only they can run |
| `batch` | Routed to `/ship:roadmap-batch` (unattended build); untagged steps go through `/ship:roadmap-next` |
| `reassess` | A stop point: its outcome decides what follows, so the next run re-plans |
| `deepl` | A live DeepL run (probe `deepl-key`); paid, so always with `owner` |
| `gemini` | A live Gemini run (probe `gemini-creds`); paid, so always with `owner` |

**How to update.** Format: `~/.claude/skills/ship/reference/roadmap-format.md`. This file holds open
work only; closed steps, Done notes and measurements go to the log.
- When a step ships, `/ship` removes its line, rewrites the item's Status to its current state (at
  most three lines), and adds the step's full text with the gate evidence to the log under
  `## <date>: <ID> <title> (PR #<n>)`.
- A step whose gate needs evidence that does not exist yet stays, with `Landed: PR #<n>; gate
  pending.` appended.
- An item with no steps left moves to the log.

**Next up** is a checkpoint: `/ship` promotes it when a step ships, or writes a **Reassess** line when
what it learned changes the plan, and `/ship:roadmap-next` confirms it instead of re-ranking unless
something changed. A **Checked** bullet (date, commit, `file:line`) on each examined item lets a later
run re-check only what changed since that commit.

### Next up

Filled in by the first `/ship:roadmap-next` run.

### Waiting for the owner

Steps that need a decision, material or a test only the owner can provide. Other steps of the
same item stay startable. `/ship:roadmap-next` reads this list; remove an entry when it is settled.

- **E3.1: give the add-on its own checkout.** Until then every job runs the branch checked out here.
- **Q1.1: pick the evaluation episodes.** Three English sources, with professional Finnish
  subtitles where they exist, under `/home/ubuntu/srtranslator-eval/`.
- **Q1.3, Q2.2, Q3.3, Q4.2, A2.1: paid comparison runs.** Each needs a live DeepL or Gemini run and
  the owner's blind reading.
- **Q3.1: decide whether the proof-read may fix wording, not only meaning.** Model, cap and default.
- **A1.2: set the proof-read env in the add-on.** After A1.1 lands.
- **E2.2: decide the plain CLI's default translator.** And whether the Selenium-era translators go.

## Priorities

Order (2026-11-05, chosen by the owner): safety of the live add-on first, then measurement, because
nothing has measured quality yet, then the changes most likely to move it, then engineering.

1. **Live-checkout safety** (E3). The add-on runs this working tree, so branch work leaks into it.
   Gate: the add-on mounts a checkout that only tracks `master`.
2. **Measure quality** (Q1). An evaluation set, a scorer and a three-way baseline. Gate: the
   baseline table and the owner's ranking in the log.
3. **Sentences that span cues** (Q2). Translate a sentence split over several cues as one DeepL
   text. Gate: Q2.2 shows a gain over the Q1.3 DeepL baseline.
4. **Proof-read in the add-on** (A1, A2). The right thinking level, and a guarded review of
   llm-subtrans output. Gate: an add-on report shows the chosen level, and `--proofread-only`
   accepts llm-subtrans output.
5. **Fluency proof-read** (Q3). Let the reviewer fix stiff Finnish under the same guards. Gate:
   the owner rates most fluency patches better.
6. **DeepL style rules and translation memory** (Q4). Gate: a measured comparison with the
   instruction preset.
7. **Engineering** (E1, E2). Function-size lint, `CLAUDE.md` budget, input robustness, CLI
   defaults. Gate: each step's own gate.

## Translation quality

### Q1: Evaluation set and scorer

- **Status:** Open; quality has only been judged by eye.
- The 2026-11-05 comparison with subtitle-translator (log) found no measured basis for "not very
  high quality", and could not say whether DeepL or llm-subtrans output was the weak one.
- [Q1.1][owner] Pick three English source episodes of different kinds (dialogue-heavy drama, fast
  comedy, action) and, where one exists, a professional Finnish subtitle for each; put them under
  `/home/ubuntu/srtranslator-eval/<title>/` as `source.en.srt` and `reference.fi.srt`. Gate: the
  three `source.en.srt` files exist.
- [Q1.2][desk] Add `srtranslator/evaluate.py` (run as `python -m srtranslator.evaluate`) with
  `tests/test_evaluate.py`: for a source, a candidate and an optional reference SRT, report cue-count
  match, empty and untranslated cues, lines over 42 characters, cues over 17 characters per second,
  broken dialogue dashes, mixed sinä/te forms, and chrF against the reference when given; also
  write a side-by-side TSV for blind reading. Pure Python, no new runtime dependency (the add-on
  installs with `--no-deps`). Gate: `make check && make test`, with fixtures for each metric.
- [Q1.3][owner][deepl][gemini][reassess] Baseline on the Q1.1 set: `srtranslator-trans` (DeepL,
  preset, proof-read), llm-subtrans through the add-on's transubs, and llm-subtrans followed by
  `srtranslator --proofread-only`; score each with Q1.2 and blind-rate 30 random cues per file.
  Gate: the table and the owner's ranking of the three in `docs/ROADMAP_LOG.md`. Needs: Q1.1, Q1.2.

### Q2: Translate sentences that span cues as one DeepL text

- **Status:** Open.
- DeepL translates each list entry on its own; `context` is only a hint
  (`srtranslator/translators/deepl_api.py:150-168`). `merge_continuations` joins only fragments of
  1.5 s or less with gaps of 0.3 s or less (`srtranslator/preprocess.py:347-353`), so most
  sentences that cross a cue boundary reach DeepL in pieces and come back with the wrong case
  endings and word order.
- [Q2.1][desk] Behind a new `--sentence-groups` flag (off by default) in
  `srtranslator/__main__.py`, group consecutive cues that form one sentence (no sentence-ending
  punctuation, gap under 1.0 s, no dialogue dash, at most 3 cues) in `srtranslator/srt_file.py`
  into one DeepL text with self-closing `<cb n="i"/>` boundary tags under `tag_handling="xml"`
  (`srtranslator/translators/deepl_api.py`), and split the translation back at the tags; when a tag
  is missing, duplicated or out of order, translate that group cue by cue. Gate: `make check && make
  test`, with fake-translator tests for grouping, split-back, tag-loss fallback, italics inside a
  group and the escaping of `&` and `<`.
- [Q2.2][owner][deepl][reassess] Run the Q1.1 set with `--sentence-groups` and score it against the
  Q1.3 DeepL baseline (Q1.2 metrics plus a blind read of the grouped cues). Gate: the comparison in
  the log and the owner's decision whether `srtranslator-trans` turns it on. Needs: Q2.1, Q1.3.
- [Q2.3][desk] Only if the owner's Q2.2 decision is to turn it on: pass `--sentence-groups` from
  `srtranslator/trans_cli.py`; otherwise drop this step. Gate: `make check && make test`, with a
  `tests/test_cli_deepl.py` case for the flag in the argv. Needs: Q2.2.

### Q3: Let the proof-read fix stiff Finnish

- **Status:** Open.
- The reviewer reports meaning errors and literal idioms only; it must not report "wording that is
  already correct but which you would have phrased differently"
  (`srtranslator/proofread/prompt.py:55`), and every patch is dropped when more than max(3, 30 %) of
  cues are patched (`srtranslator/proofread/apply.py:96-116`). Word-for-word Finnish passes through.
- [Q3.1][owner] Decide whether a fluency pass is wanted, with its model (`gemini-3.8-flash` or a Pro
  model), its change cap, and whether `srtranslator-trans` runs it by default. Gate: the decision
  recorded in the log.
- [Q3.2][desk] Add `--proofread-mode {meaning,fluency}` (default `meaning`) in
  `srtranslator/__main__.py`, a `fluency` category in `srtranslator/proofread/schema.py` and
  `srtranslator/proofread/prompt.py` (bump `PROMPT_FORMAT_VERSION`), and a separate cap for fluency
  patches in `srtranslator/proofread/apply.py`; every guard in `srtranslator/proofread/guards.py`
  still runs on them. Gate: `make check && make test`, with fake-backend tests: a fluency patch passes
  in `fluency` mode, is rejected in `meaning` mode, and still fails the negation, number, name and
  length guards. Needs: Q3.1.
- [Q3.3][owner][gemini][reassess] Run `--proofread-only --proofread-mode fluency` on the Q1.3 DeepL
  outputs and blind-rate each changed cue against the original. Gate: the share of fluency patches
  the owner rates better, in the log. Needs: Q3.2, Q1.3.

### Q4: DeepL style rules and translation memory

- **Status:** Open.
- The locked `deepl` 1.32.0 accepts `style_rule`, `translation_memory` and
  `translation_memory_threshold` on `translate_text` (checked 2026-11-05);
  `srtranslator/translators/deepl_api.py` sends none of them. Whether a style rule works for
  Finnish, combines with `custom_instructions`, and beats the preset is unknown.
- [Q4.1][desk][batch] Add `--style-rule` and `--translation-memory` (with its threshold) in
  `srtranslator/__main__.py` and `srtranslator/translators/deepl_api.py`, and let
  `srtranslator/trans_cli.py` read them from `DEEPL_STYLE_RULE` and `DEEPL_TRANSLATION_MEMORY`; send
  each only when set. Gate: `make check && make test`, with tests on the request arguments and on
  nothing being sent when unset.
- [Q4.2][owner][deepl][reassess] Create a Finnish style rule (and, if useful, a translation memory)
  in the DeepL account, run the Q1.1 set with and without it, and compare. Gate: the comparison and
  the decision in the log. Needs: Q4.1, Q1.3.

## Add-on integration

### A1: Proof-read settings in the add-on

- **Status:** Open.
- `srtranslator-trans` inherits the add-on's environment, where `GEMINI_THINKING_LEVEL=low` is set
  for transubs; `default_thinking_level()` reads that variable
  (`srtranslator/proofread/backends/gemini.py:76`), so the add-on's proof-read likely runs at `low`,
  not the `medium` default (`gemini.py:21`).
- [A1.1][desk][batch] Read `SRTRANSLATOR_PROOFREAD_THINKING` before `GEMINI_THINKING_LEVEL` in
  `srtranslator/proofread/backends/gemini.py`, log the model and thinking level actually used, and
  add both to the report (`srtranslator/proofread/report.py`, new keys only). Gate: `make check &&
  make test`, with tests in `tests/test_proofread_gemini.py` for the precedence and the report keys.
- [A1.2][owner] Set `SRTRANSLATOR_PROOFREAD_THINKING` (and `SRTRANSLATOR_PROOFREAD_MODEL` if Q3.1
  picks one) in the add-on's `.env`, restart `stremio-addon`, and run one DeepL job. Gate: its
  `.proofread.json` shows the chosen level. Needs: A1.1.

### A2: Proof-read llm-subtrans output

- **Status:** Open.
- The add-on's default engine is llm-subtrans, whose output gets no guarded review.
  `--proofread-only` needs equal cue counts and passes `_check_timeline_alignment`
  (`srtranslator/proofread/document.py:215`); llm-subtrans may merge or split cues, and the pair is
  then refused.
- [A2.1][owner][gemini][reassess] Run `srtranslator <fi.srt> --proofread-only --source <en.srt> -i en
  -o fi --proofread-dry-run` on five llm-subtrans outputs from the add-on. Gate: for each, whether
  the pair is accepted and how many patches pass, in the log.
- [A2.2][desk] When cue counts differ, pair each target cue with the source cues it overlaps in time
  in `srtranslator/proofread/document.py` and `run_proofread_only` (`srtranslator/__main__.py`), so
  merged or split cues can be reviewed. Estimate and remove the uniform shift first, which
  `_check_timeline_alignment` accepts (`MAX_OFFSET_SPREAD_SECONDS`, `document.py:208-212`), and
  refuse the pair when a target cue's overlap is ambiguous. Gate: `make check && make test`, with
  tests for a merged pair, a split pair, a uniformly shifted pair with a merged cue, and a
  non-uniformly shifted pair that is refused. Needs: A2.1.

## Engineering backlog

### E1: Code size

- **Status:** Open; three functions exceed 50 statements, no function lint runs in `make check`,
  and `CLAUDE.md` is over its byte budget.
- [E1.1][desk][batch] Turn on Ruff `PLR0915` with `lint.pylint.max-statements = 50` in `pyproject.toml`,
  and mark the current violations `# noqa: PLR0915 -- E1.2` (`main`, `srtranslator/__main__.py:515`),
  `-- E1.3` (`run_proofread`, `srtranslator/proofread/engine.py:128`) and `-- E1.4`
  (`AssFile.translate`, `srtranslator/ass_file.py:247`). Gate: `make check` green, and a probe
  function with 51 statements makes `uv run ruff check` fail.
- [E1.2][desk][batch] Split `main` in `srtranslator/__main__.py` (85 statements) by phase and drop its
  marker. Gate: `make check && make test`, behaviour unchanged. Needs: E1.1.
- [E1.3][desk][batch] Split `run_proofread` in `srtranslator/proofread/engine.py` (72 statements) by phase
  and drop its marker. Gate: `make check && make test`, behaviour unchanged. Needs: E1.1.
- [E1.4][desk][batch] Split `AssFile.translate` in `srtranslator/ass_file.py` (52 statements) by phase and
  drop its marker. Gate: `make check && make test`, behaviour unchanged. Needs: E1.1.
- [E1.5][desk] Trim CLAUDE.md (21345 bytes, budget 8000): move detail to its topic doc or the log.
  Gate: `wc -c CLAUDE.md` at most 8000, and every moved section leaves a pointer to its topic doc
  under `docs/`.

### E2: Input robustness and CLI defaults

- **Status:** Open.
- [E2.1][desk][batch] In `decode_subtitle_bytes` (`srtranslator/preprocess.py`), detect UTF-16 without a
  byte-order mark by the share of NUL bytes at even or odd offsets, as subtitle-translator does
  (`src/app/utils/encoding.ts:46-87` there), before chardet runs. Gate: `make check && make test`,
  with tests for UTF-16 LE and BE without a BOM and an unchanged cp1252 case.
- [E2.2][owner] Decide the plain `srtranslator` CLI's default translator (now `deepl-scrap`,
  `srtranslator/__main__.py:125`) and whether `deepl-scrap`, `translatepy` and `pydeeplx` (and
  Selenium) are removed. Gate: the decision recorded in the log.
- [E2.3][desk] Apply E2.2 in `srtranslator/__main__.py`, `srtranslator/translators/`,
  `pyproject.toml`, `uv.lock`, `README.md` and `docs/`. Gate: `make check && make test`. Needs: E2.2.
- [E2.4][desk] Update `CLAUDE.md` (translator list and defaults) to match E2.3. Gate: `rg -n
  'deepl-scrap' CLAUDE.md` matches only what E2.3 kept. Needs: E2.3.

### E3: Give the add-on its own checkout

- **Status:** Open.
- The add-on bind-mounts `/home/ubuntu/SRTranslator`, a symlink to this checkout, at
  `/opt/SRTranslator` and installs it editable, so every `srtranslator-trans` job imports this
  working tree, whatever branch is checked out (`docker inspect stremio-addon`, 2026-11-05).
- [E3.1][owner] Point the add-on's bind mount at a separate checkout that only tracks `master` (for
  example a `git worktree` updated after each merge), in the add-on's compose file, and restart
  `stremio-addon`. Gate: `docker inspect stremio-addon` shows the new source, and one DeepL job
  writes `<name>.fi.srt` and its report.
- [E3.2][desk] Update the add-on section of `CLAUDE.md` and drop the checkout reminder from
  `.claude/workflow.md` to match E3.1. Gate: both files name the new checkout path. Needs: E3.1.

## Explicit non-goals

- **Moving to rockbenben/subtitle-translator.** Its DeepL path sends no context, model,
  instructions or glossary; it needs Node 24 and breaks the add-on's interface. Reasons in the log
  (2026-11-05).
- **An LLM translator in this repo.** The add-on's llm-subtrans engine already translates with
  scene context; this repo keeps DeepL plus the guarded proof-read.
- **Running the proof-read after llm-subtrans inside the add-on.** That wiring belongs to the add-on
  (`translate/engines.py` there); this repo provides `--proofread-only` (A2).
