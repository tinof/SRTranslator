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

**Reassess:** owner-decision (steering 2026-12-05): the Focus is the stack upgrade (E4, E2.3) and
A1.1; Q3.1 and E2.2 are decided, and items E4 and Q5 are new.

### Waiting for the owner

Steps that need a decision, material or a test only the owner can provide. Other steps of the
same item stay startable. `/ship:roadmap-next` reads this list; remove an entry when it is settled.

- **E3.1: give the add-on its own checkout.** Until then every job runs the branch checked out here.
- **Q1.1: pick the evaluation episodes.** Three English sources, with professional Finnish
  subtitles where they exist, under `/home/ubuntu/srtranslator-eval/`.
- **Q1.3, Q2.2, Q2.6, Q3.3, Q4.2, Q5.2, A2.1: paid comparison runs.** Each needs a live DeepL or
  Gemini run and the owner's blind reading.
- **A1.2: set the proof-read env in the add-on.** After A1.1 lands.
- **A3.2: three add-on DeepL runs with kept reports.** After A3.1 lands and the add-on keeps
  each job's `.proofread.json`.
- **E4.3: one live DeepL run on the 2.0.0 lock.** About 1,000 billed characters. After E4.2 lands.
- **E4.4: raise `deepl` in the add-on image.** After E4.3.

## Priorities

Order (2026-11-05, chosen by the owner): safety of the live add-on first, then measurement, because
nothing has measured quality yet, then the changes most likely to move it, then engineering. On
2026-12-05 the owner added the stack upgrade as second.

**Focus (set 2026-12-05):** E4, E2.3, A1.1; bring the DeepL library and the lock up to date first and drop the Selenium-era translators before their dependencies are upgraded, plus the small fix for the add-on's proof-read thinking level.

1. **Live-checkout safety** (E3). The add-on runs this working tree, so branch work leaks into it.
   Outcome: Branch work in this repo can no longer change what a running add-on job does.
   Gate: the add-on mounts a checkout that only tracks `master`.
2. **Current stack** (E4). `deepl` 2.0.0, the v3 language list and a current lock. Outcome: The
   translator runs on the current DeepL library and API, and the tests here run the library
   versions the add-on runs. Gate: `uv.lock` and the add-on image both hold `deepl` 2.0.0, and
   `uv tree --outdated --depth 1` lists only the pinned `chardet`.
3. **Measure quality** (Q1). An evaluation set, a scorer and a three-way baseline. Outcome: Numbers
   and a blind reading say which engine gives the better Finnish, and whether a change helped.
   Gate: the baseline table and the owner's ranking in the log.
4. **Sentences that span cues** (Q2). Translate a sentence split over several cues as one DeepL
   text. Outcome: A sentence split over two or three subtitles comes out as one correct Finnish
   sentence. Gate: Q2.2 shows a gain over the Q1.3 DeepL baseline.
5. **Proof-read in the add-on** (A1, A2, A3). The right thinking level, and a guarded review of
   llm-subtrans output. Outcome: Every subtitle the add-on makes, from DeepL or llm-subtrans, gets
   the guarded review at the thinking level you chose. Gate: an add-on report shows the chosen
   level, and `--proofread-only` accepts llm-subtrans output.
6. **Fluency proof-read** (Q3). Let the reviewer fix stiff Finnish under the same guards. Outcome:
   Stiff, word-for-word Finnish is rewritten into natural Finnish without new meaning errors. Gate:
   the owner rates most fluency patches better.
7. **DeepL features not used yet** (Q4, Q5). Style rules, a translation memory, and the
   programme's metadata as context. Outcome: DeepL gets what it can use (style rules, a translation
   memory, what the programme is about) wherever a comparison shows it helps. Gate: a measured
   comparison with the instruction preset for each.
8. **Engineering** (E1, E2). Function-size lint, `CLAUDE.md` budget, input robustness, CLI
   defaults. Outcome: The code stays small enough to review, odd input files do not break a job,
   and the plain CLI has sensible defaults. Gate: each step's own gate.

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
  (`srtranslator/translators/deepl_api.py:152-177`). `merge_continuations` joins only fragments of
  1.5 s or less with gaps of 0.3 s or less (`srtranslator/preprocess.py:347-353`), so most
  sentences that cross a cue boundary reach DeepL in pieces and come back with the wrong case
  endings and word order.
- Prior art, read in code on 2026-12-05 (log). SRTAITranslate merges at most 3 cues under 260
  characters with gaps under 2.0 s when the previous text does not end a sentence and the next
  starts in lower case or with an ellipsis; it sends the joined plain text and splits the
  translation back at word boundaries in proportion to the source cue lengths, preferring a cut
  after punctuation (`srtai/core/pipeline.py:289-319`, `srtai/subtitles/text.py:266`).
  MontageSubs/subtitle-translator also keeps a group open across an open quotation and after a
  trailing dash or ellipsis (`app/src/lib/subtitle/sentence/grouping.ts`,
  `continuation/punctuated.ts`) and cuts at cue markers when they survive.
- DeepL documents `non_splitting_tags` for one sentence spread over several elements: cues wrapped
  in a tag listed there are translated as one sentence, and DeepL repeats a tag when the word order
  moves ("Translating XML", read 2026-12-05). Q2.1's builder weighs it against the self-closing
  `<cb/>` design.
- `tag_handling_version` `v2` is DeepL's reworked tag algorithm. An account that first used tag
  handling before 2025-12-01 stays on v1 until it sends the parameter, and v2 parses XML strictly.
  The locked library takes the parameter; `srtranslator/translators/deepl_api.py` does not send it.
- [Q2.1][desk] Behind a new `--sentence-groups` flag (off by default) in
  `srtranslator/__main__.py`, group consecutive cues that form one sentence (no sentence-ending
  punctuation, gap under 1.0 s, no dialogue dash, at most 3 cues) in `srtranslator/srt_file.py`
  into one DeepL text with self-closing `<cb n="i"/>` boundary tags under `tag_handling="xml"`
  (`srtranslator/translators/deepl_api.py`), and split the translation back at the tags; when a tag
  is missing, duplicated or out of order, translate that group cue by cue. Gate: `make check && make
  test`, with fake-translator tests for grouping, split-back, tag-loss fallback, italics inside a
  group and the escaping of `&` and `<`.
- [Q2.2][owner][deepl][reassess] Run the Q1.1 set with `--sentence-groups` (and with
  `--sentence-split proportional` when Q2.4 has landed) and score it against the
  Q1.3 DeepL baseline (Q1.2 metrics plus a blind read of the grouped cues). Gate: the comparison in
  the log and the owner's decision whether `srtranslator-trans` turns it on. Needs: Q2.1, Q1.3.
- [Q2.3][desk] Only if the owner's Q2.2 decision is to turn it on: pass `--sentence-groups` from
  `srtranslator/trans_cli.py`; otherwise drop this step. Gate: `make check && make test`, with a
  `tests/test_cli_deepl.py` case for the flag in the argv. Needs: Q2.2.
- [Q2.4][desk] Add `--sentence-split {tags,proportional}` (default `tags`) in
  `srtranslator/__main__.py`. In `proportional` mode `srtranslator/srt_file.py` sends a group as one
  plain text without boundary tags and splits the translation back at word boundaries in proportion
  to the source cue lengths, preferring a cut after punctuation; a group with fewer words than cues
  is translated cue by cue. Q2.1's tag mode falls back to cue by cue whenever DeepL moves a tag,
  which is likeliest where Finnish word order differs most. Gate: `make check && make test`, with
  fake-translator tests for a two-cue and a three-cue split, the punctuation preference, the
  too-few-words fallback and italics inside a group. Needs: Q2.1.
- [Q2.5][desk][batch] Add `--tag-handling-version {v1,v2}` in `srtranslator/__main__.py` and
  `srtranslator/translators/deepl_api.py`: send `tag_handling_version` only when the flag is set,
  and log once the version DeepL reports (`TextResult.tag_handling_version`, read with `getattr`
  because `deepl` 1.32 lacks it). Gate: `make check && make test`, with `tests/test_deepl_api.py`
  cases for the request keyword set and unset.
- [Q2.6][owner][deepl][reassess] Translate one Q1.1 episode with `--tag-handling-version v1` and
  with `v2` and compare the cues that hold `<i>`: tags lost, moved or unbalanced, and the Finnish
  inside them. Gate: the counts and the owner's choice of the version `srtranslator-trans` sends, in
  the log. Needs: Q2.5, Q1.1.

### Q3: Let the proof-read fix stiff Finnish

- **Status:** Open.
- The reviewer reports meaning errors and literal idioms only; it must not report "wording that is
  already correct but which you would have phrased differently"
  (`srtranslator/proofread/prompt.py:55`), and every patch is dropped when more than max(3, 30 %) of
  cues are patched (`srtranslator/proofread/apply.py:96-116`). Word-for-word Finnish passes through.
- **Decided 2026-12-05 (owner):** build the fluency pass as an option: `--proofread-mode fluency`,
  the model of the meaning pass, and its own cap of 15 % of cues. `srtranslator-trans` does not turn
  it on; that is decided with the Q3.3 rating. (Q3.1, in the log.)
- [Q3.2][desk] Add `--proofread-mode {meaning,fluency}` (default `meaning`) in
  `srtranslator/__main__.py`, a `fluency` category in `srtranslator/proofread/schema.py` and
  `srtranslator/proofread/prompt.py` (bump `PROMPT_FORMAT_VERSION`), and a separate cap for fluency
  patches (15 % of cues, with the floor of three) in `srtranslator/proofread/apply.py`; every guard in `srtranslator/proofread/guards.py`
  still runs on them. Gate: `make check && make test`, with fake-backend tests: a fluency patch passes
  in `fluency` mode, is rejected in `meaning` mode, and still fails the negation, number, name and
  length guards.
- [Q3.3][owner][gemini][reassess] Run `--proofread-only --proofread-mode fluency` on the Q1.3 DeepL
  outputs and blind-rate each changed cue against the original. Gate: the share of fluency patches
  the owner rates better, and the owner's decision whether `srtranslator-trans` turns the mode on,
  in the log. Needs: Q3.2, Q1.3.

### Q4: DeepL style rules and translation memory

- **Status:** Open.
- The locked `deepl` 1.32.0 accepts `style_rule`, `translation_memory` and
  `translation_memory_threshold` on `translate_text` (checked 2026-11-05);
  `srtranslator/translators/deepl_api.py` sends none of them. Whether a style rule works for
  Finnish, combines with `custom_instructions`, and beats the preset is unknown.
- `/v3/languages?resource=translate_text` reports `style_rules` and `translation_memory` as `stable`
  for `fi` (read 2026-12-05), so both are available for Finnish. Whether they beat the preset is
  still unmeasured.
- A style profile (`style_profile`, `deepl` 1.33; `/v3/style_profiles`) bundles glossaries, style
  rule lists and translation memories under one ID. DeepL answers `400` when a request combines it
  with a glossary, a style rule, a translation memory or `custom_instructions` ("Using style
  profiles", read 2026-12-05). With a profile the Finnish preset therefore has to live in the
  profile's style rule list, which takes custom instructions of its own.
- [Q4.1][desk][batch] Add `--style-rule` and `--translation-memory` (with its threshold) in
  `srtranslator/__main__.py` and `srtranslator/translators/deepl_api.py`, and let
  `srtranslator/trans_cli.py` read them from `DEEPL_STYLE_RULE` and `DEEPL_TRANSLATION_MEMORY`; send
  each only when set. Gate: `make check && make test`, with tests on the request arguments and on
  nothing being sent when unset.
- [Q4.2][owner][deepl][reassess] Create a Finnish style rule (and, if useful, a translation memory)
  in the DeepL account, run the Q1.1 set with and without it, and compare. Gate: the comparison and
  the decision in the log. Needs: Q4.1, Q1.3.
- [Q4.3][desk][batch] Add `--style-profile` in `srtranslator/__main__.py` and
  `srtranslator/translators/deepl_api.py`, and let `srtranslator/trans_cli.py` read it from
  `DEEPL_STYLE_PROFILE`. When it is set, send `style_profile` and leave out `custom_instructions`,
  the glossary, the style rule, the translation memory and its threshold, with one warning that
  names what was left out. Gate: `make check && make test`, with tests on the request arguments
  with and without the profile, one of them with a translation memory and a threshold configured,
  and a `tests/test_cli_deepl.py` case for the variable. Needs: Q4.1, E4.2.

### Q5: Programme metadata as DeepL context

- **Status:** Open.
- yeager/kodi-subtitle-translator sends one line such as `TV series: <name> | Season 1, Episode 2 |
  Genre: <genre> | <plot, 150 characters>` as DeepL's `context` (`lib/translators.py:60-83` and
  `:224-227` at `520fd38`). Here `--context` exists (`srtranslator/__main__.py:175`) and `DeeplApi`
  puts it before the dialogue context, but `srtranslator-trans` never sets it. Context is not billed.
- The add-on knows the title of each job; this repo sees only a file name. An environment variable
  leaves the add-on's call `<bin> -s <source> [-l <target>] <file>` unchanged.
- [Q5.1][desk][batch] In `srtranslator/trans_cli.py`, read `SRTRANSLATOR_CONTEXT` and pass its text,
  cut to 2,000 characters, as `--context`; unset or blank leaves the argv as it is now. Gate: `make
  check && make test`, with `tests/test_cli_deepl.py` cases for a set, an unset and an over-long
  value.
- [Q5.2][owner][deepl][reassess] Run the Q1.1 set with and without a context line (title, genre and
  two sentences of plot), and score both with Q1.2 and a blind read of 30 cues per file. Gate: the
  comparison in the log and the owner's decision whether the add-on sets the variable for each job.
  Needs: Q5.1, Q1.3.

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
- [A1.2][owner] Set `SRTRANSLATOR_PROOFREAD_THINKING` in the add-on's `.env`, restart `stremio-addon`, and run one DeepL job. Gate: its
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

### A3: Corrections the length guards refuse

- **Status:** Open; the cause is not established.
- In the add-on's first run that logged reasons (Dig S01E01, Claude Sonnet 5.5, 2026-12-05), 101
  corrections were applied and 27 refused: 11 `too_long`, 10 `too_fast_to_read`, 3 `no_change` and
  one each of `italic_markup`, `line_count_changed` and `negation_changed`. None was a
  `stale_precondition`. A refused correction leaves DeepL's line, meaning error included. The
  add-on deletes the report with the job, so the refused texts are unknown (log, 2026-12-05).
- Two candidates in this code, untested. The reviewer gets no number: the instruction says "about
  as long" (`srtranslator/proofread/prompt.py:67`) and the transcript prints times as `MM:SS`
  (`prompt.py:117-123`). And `too_long` is relative, 25 % over the quoted line
  (`srtranslator/proofread/guards.py:173-197`, `engine.py:39`), so a 10-character line may grow to 12.
- `too_fast_to_read` measures the raw cue duration against 19.55 cps (`guards.py:173-197`), before
  `fix-finnish-subs` extends a cue into free time after it (sisusub
  `docs/dev-notes-2026-12-05-srtranslator.md`).
- Do not relax `check_precondition` by ignoring line breaks. `check_structure` counts the lines of
  `patch.before`, not of the cue (`guards.py:111`), so a one-line quote of a two-speaker cue would
  pass and the correction would merge the speakers.
- Sonnet applied 101 corrections where Gemini Flash applied 19 on the neighbouring episode. Only
  the categories and severities in a kept report can say whether that is errors found or rewording.
- Fixes to choose from in A3.2, none scheduled: print each cue's character budget in the transcript;
  one repair round for length rejections; an absolute floor under the relative cap; a speed check
  that counts the free time after the cue.
- [A3.1][desk] For each `too_long` and `too_fast_to_read` rejection, record the measured lengths,
  the cue duration, the speed and the limit that applied, as a new key on the rejected entry of the
  report (`srtranslator/proofread/guards.py`, `apply.py`, `models.py`, `report.py`; new keys only,
  the add-on reads this file). Gate: `make check && make test`, with tests for the detail of both
  reasons and for the existing keys staying as they are.
- [A3.2][owner][deepl][reassess] Once the add-on keeps each job's `.proofread.json`, run three DeepL
  translations through it and hand over the reports. Gate: a table in the log per report
  (rejections by reason; for length rejections how far over the limit and whether free time
  followed the cue; applied corrections by category and severity), and the owner's choice among the
  fixes above. Needs: A3.1.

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
- **Decided 2026-12-05 (owner):** `deepl-api` becomes the plain CLI's default, and `deepl-scrap`,
  `translatepy` and `pydeeplx` are removed with their dependencies. (E2.2, in the log.)
- [E2.3][desk] Make `deepl-api` the default translator in `srtranslator/__main__.py` (now
  `deepl-scrap`, `:125`); delete `deepl_scrap.py`, `pydeeplx.py`, `translatepy.py` and
  `selenium_utils.py` from `srtranslator/translators/` with their `-t` choices; remove `selenium`,
  `free_proxy`, `translatepy`, `PyDeepLX` and `webdriverdownloader` from `pyproject.toml` and
  `uv.lock`; and update `README.md`, `docs/` and `examples/`. Gate: `make check && make test`, and
  `rg -il -g '!ROADMAP_LOG.md' 'selenium|translatepy|pydeeplx|deepl.scrap|free_proxy|webdriverdownloader'
  srtranslator pyproject.toml README.md docs examples` prints nothing (the log keeps its history).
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

### E4: Current DeepL library and dependencies

- **Status:** Partial; empty texts no longer reach DeepL (E4.1) and the v3 source languages are
  accepted (E4.5), both in the log; `uv.lock` still holds `deepl` 1.32.0 (2.0.0 is E4.2).
- The add-on image runs `deepl` 1.33.0, `google-genai` 2.34.0 and `pydantic` 2.14.2 (`docker exec
  stremio-addon`, 2026-12-05); this lock holds 1.32.0, 2.24.0 and 2.13.5. The add-on installs with
  `--no-deps`, so this lock decides only what CI and local runs use: CI tests older libraries than
  production runs.
- `deepl` 2.0.0 raises `ValueError` for a list of texts that holds `""`; 1.32.0 sends it (both run
  on 2026-12-05). `AssFile.translate` sends every event text, empty ones included
  (`srtranslator/ass_file.py:290`); since E4.1 `DeeplApi` keeps them out of the request. Every
  keyword `DeeplApi._request_kwargs` sends is still a parameter in 2.0.0, and the client's retry
  and timeout defaults keep their values (5 and 10 s). The suite replaces `DeepLClient` with a fake (`tests/test_deepl_api.py:40`), so it cannot show
  that an upgrade is safe.
- Text translation stays on `/v2/translate`. Only the language list moved: `/v3/languages` replaces
  the deprecated `/v2/languages`, from which the tables in `srtranslator/trans_cli.py` were copied
  on 2026-10-06. The changelog notes and the survey are in the log (2026-12-05).
- [E4.2][desk][batch] Raise `deepl` to 2.0.0 in `uv.lock` and its floor to `>=1.33` in
  `pyproject.toml` (the add-on image has 1.33.0), and add `tests/test_deepl_contract.py`. It checks
  against the installed library, without a request, that every keyword `DeeplApi._request_kwargs`
  can produce is a parameter of `deepl.DeepLClient.translate_text` and that `deepl.TextResult` takes
  `billed_characters` and `model_type_used`. Gate: `make check && make test` with `uv.lock` at
  `deepl` 2.0.0, and the new test also passes under `uv run --with 'deepl==1.33.0' pytest
  tests/test_deepl_contract.py`. Needs: E4.1.
- [E4.3][owner][deepl] Live smoke run on the 2.0.0 lock: `uv run srtranslator <sample>.srt -i en -o
  fi -t deepl-api --no-proofread` on a sample of about 20 cues (about 1,000 billed characters).
  Gate: the Finnish file is written, and the log shows `DeepL model used` and the billed
  characters. Needs: E4.2.
- [E4.4][owner] In the add-on (`/home/ubuntu/stremio-subtitles-add-on`), raise `deepl` to 2.0.0 in
  its `pyproject.toml` and `uv.lock`, rebuild the image, restart `stremio-addon` and run one DeepL
  job. Gate: `docker exec stremio-addon python -c "import deepl; print(deepl.__version__)"` prints
  `2.0.0`, and the job writes `<name>.fi.srt` and its report. Needs: E4.3.
- [E4.6][desk] Run `uv lock --upgrade` (`uv.lock`; `chardet` stays under its `<6` pin, see
  `CLAUDE.md`) and fix what the newer `ruff` and `basedpyright` report in `srtranslator/` and
  `tests/`. Behind on 2026-12-05: `google-genai`, `pydantic`, `ruff` (0.14.14), `basedpyright`
  (1.37.2) and `pytest` (9.0.2). Gate: `make check && make test`, and `uv tree --outdated --depth 1`
  lists only `chardet`. Needs: E4.2, E2.3.

## Explicit non-goals

- **Moving to rockbenben/subtitle-translator.** Its DeepL path sends no context, model,
  instructions or glossary; it needs Node 24 and breaks the add-on's interface. Reasons in the log
  (2026-11-05).
- **An LLM translator in this repo.** The add-on's llm-subtrans engine already translates with
  scene context; this repo keeps DeepL plus the guarded proof-read.
- **Running the proof-read after llm-subtrans inside the add-on.** That wiring belongs to the add-on
  (`translate/engines.py` there); this repo provides `--proofread-only` (A2).
