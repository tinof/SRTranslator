# SRTranslator roadmap log

Closed steps go here as `## <date>: <ID> <title> (PR #<n>)`, with the step's full text and its gate
evidence. Measurements and long evidence go here too.

## 2026-11-05: comparison with rockbenben/subtitle-translator (no PR)

Seven agents read both codebases (subtitle-translator at `bb4b25b`, 2026-11-03); two verifiers then
checked the load-bearing claims against the code. Verdict: do not migrate.

- Its DeepL request is `{text, target_lang, authKey, tag_handling: "html", source_lang}` only
  (`src/app/lib/translation/services/traditional.ts:261-270`): no context, no `model_type`, no
  custom instructions, and glossaries are unsupported for DeepL (`registry.ts:2860`).
- By default it posts the DeepL key to `https://api-edgeone.newzone.top/api/deepl`
  (`services/shared.ts:166`); the CLI's `--url` overrides it.
- Its LLM mode translates physical lines, not cues, 50 per window with 25 lines of context on each
  side, and its prompt says "NEVER merge lines" (`contextTranslation.ts:331`).
- Its CLI names output `movie.en.fi.srt` (`scripts/cli.ts:697-698,751`), reads keys only from a flag
  or a settings file, writes no proof-read report, and needs Node 24. Engine tests: none (one file
  of 4 timecode tests).
- It has no SDH filter, fragment merging, SRT italics handling, wrap, proof-read or MKV extraction.
- Ours: the likely limits are DeepL translating each cue on its own with `context` as a hint, no
  memory of sinä/te or names across an episode, and a proof-read that fixes meaning, not wording.
  The add-on's default engine, llm-subtrans, already translates with scene context. Nothing has
  been measured yet.

## 2026-12-05: stack check and survey of DeepL subtitle projects (no PR)

One session read the lock, the add-on image, the `deepl` changelog, the live `/v3/languages` answer
and three projects' code. It led to items E4 and Q5 and to steps Q2.4 to Q2.6 and Q4.3.

Stack:

- `uv.lock`: `deepl` 1.32.0, `google-genai` 2.24.0, `pydantic` 2.13.5, `selenium` 4.40.0, `ruff`
  0.14.14, `basedpyright` 1.37.2, `pytest` 9.0.2, `chardet` 5.2.0 (pinned). The add-on image:
  `deepl` 1.33.0, `google-genai` 2.34.0, `pydantic` 2.14.2, `anthropic` 2.5.0, `chardet` 5.2.0.
- `deepl` 1.33.0 (2026-11-02) added `style_profile`, `get_languages_for_resource()` on
  `/v3/languages`, `TextResult.tag_handling_version`, and a glossary without `source_lang`; its
  `get_source_languages()` and `get_target_languages()` moved to `/v3/languages`.
- `deepl` 2.0.0 (2026-11-24) lists 68 breaking changes. The one that reaches this code:
  `translate_text()` raises `ValueError` when a list holds `""`. Run offline against both versions:
  2.0.0 raises before the request, 1.32.0 sends it. `DeepLClient` no longer extends `Translator`,
  and `max_retries` and `timeout_s` are client options with the old module defaults (5 and 10.0).
- Checked by `inspect` under `uv run --with 'deepl==2.0.0'`: every keyword of
  `DeeplApi._request_kwargs` is a parameter of `translate_text`, and `TextResult` takes
  `billed_characters` and `model_type_used`. The suite (280 tests) passes there too, but it replaces
  `DeepLClient` with a fake, so that run exercised no 2.0.0 code.
- `GET /v3/languages?resource=translate_text` (live, free): 114 source languages against 101 in
  `DEEPL_SOURCE_LANGUAGES`. New: `ace`, `bho`, `ceb`, `ckb`, `gom`, `kmr`, `lmo`, `mai`, `pag`,
  `pam`, `prs`, `scn`, `yue`. None of ours is gone, and every target code in `SUPPORTED_LANGUAGES`
  is still valid. Features for `fi`: `auto_detection`, `glossary`, `style_rules`, `tag_handling`,
  `translation_memory`, all `stable`; no `formality`.

Projects, read in code:

- MontageSubs/subtitle-translator (TypeScript, `11af0b0`, 2026-12-02). Groups cues into sentences
  by the punctuation at cue edges, a 200 ms gap, a 1.5 s scene limit and an open-quote state
  (`app/src/lib/subtitle/sentence/grouping.ts`, `continuation/punctuated.ts`, `timing.ts`), sends
  them with cue markers, and cuts the translation at the markers or by aligning punctuation
  (`workers/api/src/subtitle/merge/`).
- MaloneFreak/SRTAITranslate (Python, `ab77263`, 2026-10-14). Merges up to 3 cues for engines
  without context and splits back with `split_proportional` (`srtai/subtitles/text.py:266`); a
  sentence it cannot split is translated line by line (`srtai/core/pipeline.py:238-258`). Its DeepL
  request sends `tag_handling: "html"` and at most 2,000 characters of context, with no model type
  (`srtai/engines/deepl.py:38-51`).
- yeager/kodi-subtitle-translator (Python, `520fd38`, 2026-12-04). Sends title, season and
  episode, genre and 150 characters of plot as DeepL `context` (`lib/translators.py:60-83`).

Not taken up:

- A cache of translated lines (SRTAITranslate, `srtai/core/cache.py`): here each cue is translated
  with its scene as context, so the same line may rightly come out differently.
- Name detection and marker-protected glossary terms (MontageSubs): the Finnish preset already
  keeps names unchanged.
- DeepL `formality` (the Kodi add-on sends `prefer_less`): `fi` has no formality feature.
- Sending the glossary under auto-detection, which `deepl` 1.33 allows: `srtranslator-trans` has no
  glossary option and always gets a source language from the add-on. The owner dropped the step on
  2026-12-05.

Gemini 4 Neon's second opinion on the Focus differed: nothing is broken on `deepl` 1.33.0, so it
would build E3.1, A1 and Q1.1 to Q1.2 first and keep the upgrade below Q1. The owner kept the stack
first and added A1.1 to the Focus.

## 2026-12-05: proof-read rejections in the add-on (no PR)

Read from the add-on's `data/activity-log.db` (read-only). The add-on logs reasons since its PR
#173; it deletes each job's `.proofread.json`, so the refused texts are gone.

| Run (2026-12-05) | Reviewer | Applied | Refused | Reasons | Cost |
|---|---|---|---|---|---|
| Dig S01E02, 10:38 | `gemini-3.8-flash` | 19 | 4 | not recorded | $0.038 |
| Dig S01E03, 13:52 | `claude-sonnet-5-5` | 30 | 15 | not recorded | $0.128 |
| Dig S01E01, 14:32 | `claude-sonnet-5-5` | 101 | 27 | 11 `too_long`, 10 `too_fast_to_read`, 3 `no_change`, 1 `italic_markup`, 1 `line_count_changed`, 1 `negation_changed` | $0.210 |

- The add-on session had suspected `stale_precondition` from two-speaker cues quoted on one line.
  The one run with reasons has none. The 15 refusals of S01E03 stay unexplained.
- sisusub was checked as the fixer and as a possible proof-reader. As the fixer it is in step: the
  image runs its checkout at `b55839b`, and `finishing.FIXER_ARGS` matches its contract. Its AI
  review never sees the source language, so it cannot do this stage. Notes for its roadmap are in
  that repo, `docs/dev-notes-2026-12-05-srtranslator.md` (uncommitted on 2026-12-05).
- Asked of the add-on session: keep the whole report per job, and log applied corrections by
  category and severity.

## 2026-12-05: Q3.1 Decide the fluency pass (steering, no PR)

- [Q3.1][owner] Decide whether a fluency pass is wanted, with its model (`gemini-3.8-flash` or a Pro
  model), its change cap, and whether `srtranslator-trans` runs it by default. Gate: the decision
  recorded in the log.
- **Decided 2026-12-05 (owner):** build it as an option: `--proofread-mode fluency`, the model of
  the meaning pass, and its own cap of 15 % of cues. `srtranslator-trans` does not turn it on; that
  is decided with the Q3.3 rating.

## 2026-12-05: E2.2 Decide the plain CLI's default translator (steering, no PR)

- [E2.2][owner] Decide the plain `srtranslator` CLI's default translator (now `deepl-scrap`,
  `srtranslator/__main__.py:125`) and whether `deepl-scrap`, `translatepy` and `pydeeplx` (and
  Selenium) are removed. Gate: the decision recorded in the log.
- **Decided 2026-12-05 (owner):** `deepl-api` becomes the default, and `deepl-scrap`, `translatepy`
  and `pydeeplx` are removed with `selenium`, `free_proxy`, `translatepy`, `PyDeepLX` and
  `webdriverdownloader`.

## 2026-12-05: E4.1 Skip empty texts in DeepL requests (PR #6)

- [E4.1][desk][batch] In `srtranslator/translators/deepl_api.py`, do not send a text that is empty
  after `strip()`: `translate_batch` returns it unchanged at its position and sends the others, and
  `translate_single` returns it without a request. Gate: `make check && make test`, with tests in
  `tests/test_deepl_api.py`: a batch with an empty entry keeps its order and sends only the other
  texts, and a batch of only empty texts sends no request.
- Evidence: `make check && make test` (287 passed) and CI on PR #6. New tests in
  `tests/test_deepl_api.py`: `test_batch_skips_empty_and_whitespace_texts`,
  `test_batch_of_only_empty_texts_sends_no_request`,
  `test_batch_chunks_only_non_empty_texts_by_max_items` and
  `test_translate_single_skips_empty_or_whitespace_text`.
- Resolution: `translate_batch` sends only the non-empty texts, still in requests of at most
  `max_items`, and writes each result back to its index with `zip(..., strict=True)`, so a result
  count that differs from the request now raises. Built by Gemini 4 Neon (T3) in
  `/ship:roadmap-batch` batch 1; cold Opus review LGTM.

## 2026-12-05: E4.5 Accept the DeepL v3 source languages (PR #7)

- [E4.5][desk][batch] In `srtranslator/trans_cli.py`, add the source codes that
  `/v3/languages?resource=translate_text` lists beyond the current table (`ace`, `bho`, `ceb`,
  `ckb`, `gom`, `kmr`, `lmo`, `mai`, `pag`, `pam`, `prs`, `scn`, `yue`; read 2026-12-05) to
  `DEEPL_SOURCE_LANGUAGES`, and name the v3 endpoint and the date in its comment. The table stays
  static: a job makes no languages request. Gate: `make check && make test`, with a
  `tests/test_cli_deepl.py` case that `-s yue` reaches the argv as `yue`, not `auto`.
- Evidence: `make check && make test` (283 passed) and CI on PR #7.
  `test_trans_passes_v3_source_language` checks `--src-lang yue` in the argv and an empty stderr;
  `test_source_language_codes` gained `yue` and `ckb`. The reviewer ran the new cases against
  `origin/master`, where all three fail.
- Resolution: the set holds 114 codes, the count the 2026-12-05 v3 answer gave. No other table
  changed. Built by Gemini 4 Neon (T3) in `/ship:roadmap-batch` batch 1; cold Opus review LGTM.

## 2026-12-05: E4.2 Lock deepl 2.0.0 with a contract test (PR #10)

- [E4.2][desk][batch] Raise `deepl` to 2.0.0 in `uv.lock` and its floor to `>=1.33` in
  `pyproject.toml` (the add-on image has 1.33.0), and add `tests/test_deepl_contract.py`. It checks
  against the installed library, without a request, that every keyword `DeeplApi._request_kwargs`
  can produce is a parameter of `deepl.DeepLClient.translate_text` and that `deepl.TextResult` takes
  `billed_characters` and `model_type_used`. Gate: `make check && make test` with `uv.lock` at
  `deepl` 2.0.0, and the new test also passes under `uv run --with 'deepl==1.33.0' pytest
  tests/test_deepl_contract.py`. Needs: E4.1.
- Evidence: `make check && make test` on the 2.0.0 lock (292 passed),
  `uv run --with 'deepl==1.33.0' pytest tests/test_deepl_contract.py` (2 passed) and CI on PR #10.
  The reviewer also ran the new test on `origin/master` with 1.32.0 (2 passed) and saw a bogus
  keyword in `_request_kwargs` fail it.
- Resolution: only `deepl` moved in the lock. The test builds `DeeplApi` with every option set and
  compares the keys with the `translate_text` signature, then binds them. Q2.5 merged after it with
  a new key the test does not set yet (E4.7). Built by Gemini 4 Neon (T3) in `/ship:roadmap-batch`
  batch 1; cold Opus review LGTM.

## 2026-12-05: Q2.5 Add --tag-handling-version (PR #11)

- [Q2.5][desk][batch] Add `--tag-handling-version {v1,v2}` in `srtranslator/__main__.py` and
  `srtranslator/translators/deepl_api.py`: send `tag_handling_version` only when the flag is set,
  and log once the version DeepL reports (`TextResult.tag_handling_version`, read with `getattr`
  because `deepl` 1.32 lacks it). Gate: `make check && make test`, with `tests/test_deepl_api.py`
  cases for the request keyword set and unset.
- Evidence: `make check && make test` (297 passed) and CI on PR #11. New tests in
  `tests/test_deepl_api.py` (key sent when set, absent when unset, version logged once, no log
  without the attribute) and `tests/test_cli_deepl.py` (pass-through, default omission, usage error
  for another translator).
- Resolution: the flag is a usage error with any translator but `deepl-api`, like `--glossary-id`.
  `srtranslator-trans` does not pass it (Q2.6). `deepl` 2.0.0's `TextResult` has the attribute, so
  the version line prints on the current lock. README gained the flag in the docs PR. Built by
  Gemini 4 Neon (T3) in `/ship:roadmap-batch` batch 1; cold Opus review LGTM.

## 2026-12-05: E4.7 Cover tag_handling_version in the DeepL contract test (PR #13)

- [E4.7][desk][batch] In `tests/test_deepl_contract.py`, build the `DeeplApi` with
  `tag_handling_version` set as well, so the keyword check covers the key Q2.5 added after the test
  was written. Gate: `make check && make test`, and the test fails when the request key is renamed.
- Evidence: `make check && make test` (299 passed), `uv run --with 'deepl==1.33.0' pytest
  tests/test_deepl_contract.py` (2 passed) and CI on PR #13. Renaming the key in
  `_request_kwargs` made the test fail, in the main session's run and the reviewer's.
- Resolution: the test also asserts that every optional request key is produced, so a key that
  goes missing fails it too. Written by `/ship:roadmap-batch` batch 1 as a follow-up of E4.2 and
  Q2.5; built by Gemini 4 Neon (T3) in batch 2; cold Opus review LGTM.

## 2026-12-05: A1.1 Let SRTRANSLATOR_PROOFREAD_THINKING set the proof-read thinking level (PR #15)

- [A1.1][desk][batch] Read `SRTRANSLATOR_PROOFREAD_THINKING` before `GEMINI_THINKING_LEVEL` in
  `srtranslator/proofread/backends/gemini.py`, log the model and thinking level actually used, and
  add both to the report (`srtranslator/proofread/report.py`, new keys only). Gate: `make check &&
  make test`, with tests in `tests/test_proofread_gemini.py` for the precedence and the report keys.
- Evidence: `make check && make test` (308 passed) and CI on PR #15. Precedence and blank-value
  tests in `tests/test_proofread_gemini.py`; `test_proofread_thinking_env_reaches_report_and_info_log`
  in `tests/test_proofread_cli.py` runs the fake backend, which takes Gemini's defaults, and
  checks the report keys and the INFO line. The reviewer saw the four new tests fail on
  `origin/master`.
- Resolution: the report already had `model` and `thinking_level`, so `report.py` did not change;
  the step text predated that. Blank values fall through to the next source. The review found two
  P2 doc gaps: the `--proofread-thinking` help (fixed by an Opus fix round, with README) and the
  `CONFIGURATION.md` table (fixed by the main session). Built by Gemini 4 Neon (T3) in
  `/ship:roadmap-batch` batch 2, kept open for its last fix, reviewed again and merged in batch 3
  (resumed 1); cold Opus review LGTM.

## 2026-12-05: Q5.1 Pass SRTRANSLATOR_CONTEXT to DeepL from srtranslator-trans (PR #16)

- [Q5.1][desk][batch] In `srtranslator/trans_cli.py`, read `SRTRANSLATOR_CONTEXT` and pass its text,
  cut to 2,000 characters, as `--context`; unset or blank leaves the argv as it is now. Gate: `make
  check && make test`, with `tests/test_cli_deepl.py` cases for a set, an unset and an over-long
  value.
- Evidence: `make check && make test` (307 passed) and CI on PR #16. `tests/test_cli_deepl.py`
  covers a set, blank, over-long, deferred-proofread and dash-led value.
- Resolution: the value travels as one `--context=<text>` token. The review found that a one-word
  value starting with `-` made argparse exit 2 when it was a separate token; an Opus fix round
  changed that, and the re-review was LGTM. The README's `srtranslator-trans` section gained the
  variable in the docs PR. Built by Gemini 4 Neon (T3) in `/ship:roadmap-batch` batch 3.

## 2026-12-05: Q4.1 Add DeepL style rule and translation memory options (PR #18)

- [Q4.1][desk][batch] Add `--style-rule` and `--translation-memory` (with its threshold) in
  `srtranslator/__main__.py` and `srtranslator/translators/deepl_api.py`, and let
  `srtranslator/trans_cli.py` read them from `DEEPL_STYLE_RULE` and `DEEPL_TRANSLATION_MEMORY`; send
  each only when set. Gate: `make check && make test`, with tests on the request arguments and on
  nothing being sent when unset.
- Evidence: `make check && make test` (340 passed), `uv run --with 'deepl==1.33.0' pytest
  tests/test_deepl_contract.py` (2 passed) and CI on PR #18. The reviewer ran the new unset and
  blank-variable tests on `origin/master`, where all 9 pass, so nothing changes without the options.
- Resolution: `--translation-memory-threshold N` (0-100) needs `--translation-memory`; all three
  flags are a usage error with another translator. `srtranslator-trans` passes each variable as one
  `--flag=value` token and reads no threshold variable. Neither keyword needs a source language in
  `deepl` 2.0.0, so `auto` keeps them. The contract test covers the three keys. README gained the
  flags and variables in the docs PR. Built by Gemini 4 Neon (T3) in `/ship:roadmap-batch` batch 4;
  cold Opus review LGTM.

## 2026-12-05: E2.1 Detect UTF-16 subtitles without a byte-order mark (PR #19)

- [E2.1][desk][batch] In `decode_subtitle_bytes` (`srtranslator/preprocess.py`), detect UTF-16 without a
  byte-order mark by the share of NUL bytes at even or odd offsets, as subtitle-translator does
  (`src/app/utils/encoding.ts:46-87` there), before chardet runs. Gate: `make check && make test`,
  with tests for UTF-16 LE and BE without a BOM and an unchanged cp1252 case.
- Evidence: `make check && make test` (322 passed) and CI on PR #19. `test_decode_bomless_utf16`
  covers LE and BE; the existing `test_short_files_decode_in_their_own_encoding` keeps the cp1252,
  cp1250 and cp1251 cases and passed on `origin/master` with the branch's test file. The reviewer
  also decoded 199-cue CJK, Cyrillic and Finnish files in both byte orders.
- Resolution: `_bomless_utf16_encoding` runs before the UTF-8 attempt, because NUL is valid UTF-8.
  It samples 4,096 bytes and needs at least 30 % NUL at one parity and at most 5 % at the other;
  the thresholds were not compared with subtitle-translator's. chardet settings are unchanged.
  Built by Gemini 4 Neon (T3) in `/ship:roadmap-batch` batch 4; cold Opus review LGTM.

## 2026-12-06: E2.3 Make deepl-api the default and drop the Selenium-era translators (PR #22)

- [E2.3][desk] Make `deepl-api` the default translator in `srtranslator/__main__.py` (now
  `deepl-scrap`, `:125`); delete `deepl_scrap.py`, `pydeeplx.py`, `translatepy.py` and
  `selenium_utils.py` from `srtranslator/translators/` with their `-t` choices; remove `selenium`,
  `free_proxy`, `translatepy`, `PyDeepLX` and `webdriverdownloader` from `pyproject.toml` and
  `uv.lock`; and update `README.md`, `docs/` and `examples/`. Gate: `make check && make test`, and
  `rg -il -g '!ROADMAP_LOG.md' 'selenium|translatepy|pydeeplx|deepl.scrap|free_proxy|webdriverdownloader'
  srtranslator pyproject.toml README.md docs examples` prints nothing (the log keeps its history).
- **Decided 2026-12-06 (agent, recommended; owner may override):** E2.3 also removes the flags
  that only served the removed translators (`-s/--show-browser`, `--proxies`, `MOZ_HEADLESS`),
  deletes the scraper-only `examples/custom_proxy.py` and `examples/tor_service.py`, and drops the
  browser setup from `Dockerfile` and `docker-compose.yml.example`; not kept as no-op flags.
- Evidence: `make check && make test` (349 passed) and CI on PR #22; the step's `rg -il` sweep
  prints nothing. New tests: `test_deepl_api_is_the_default_translator` (key, model and
  `keep_italics`), `test_default_translator_needs_a_key`, and
  `test_removed_translators_and_flags_are_rejected` (all three `-t` choices, `-s`,
  `--show-browser`, `--proxies`). The lock change only removes packages; `deepl` stays 2.0.0 and
  `chardet` 5.2.0.
- Resolution: `-t` keeps one choice, `deepl-api`, and `main()` lost the branch that rejected DeepL
  options for other translators. `docs/create_translator.md` now names `translate_single`, the
  abstract method. The `Dockerfile` still copies a missing `requirements.txt` (older, not fixed).
  Built by the main session after a Gemini 4 Neon plan check; CodeRabbit and the Neon extra pass
  said LGTM.

## 2026-12-06: E4.6 Upgrade the lock and fix the new lint (PR #23)

- [E4.6][desk] Run `uv lock --upgrade` (`uv.lock`; `chardet` stays under its `<6` pin, see
  `CLAUDE.md`) and fix what the newer `ruff` and `basedpyright` report in `srtranslator/` and
  `tests/`. Behind on 2026-12-05: `google-genai`, `pydantic`, `ruff` (0.14.14), `basedpyright`
  (1.37.2) and `pytest` (9.0.2). Gate: `make check && make test`, and `uv tree --outdated --depth 1`
  lists only `chardet`. Needs: E2.3.
- **Decided 2026-12-06 (agent, recommended; owner may override):** E4.6 adds offline
  `google-genai` contract tests (`tests/test_gemini_contract.py`) for the move to 3.x, as E4.2
  did for `deepl`; not taken: relying on the fake-client tests alone.
- Evidence: `make check && make test` (356 passed) on Python 3.12 and CI on PR #23; pytest on
  3.10 (`google-genai` 2.33.0) and 3.11 (3.7.0); `uv tree --outdated --depth 1` lists only
  `chardet` 5.2.0. Lock: ruff 0.17.6, basedpyright 1.40.2, pytest 9.2.0, pydantic 2.14.4,
  google-genai 3.7.0 (2.33.0 on Python 3.10, where 3.x does not install); `deepl` stays 2.0.0.
- Resolution: ruff 0.17 enables a larger default rule set and formats Python code blocks in
  Markdown; all 42 findings are fixed in code with behaviour unchanged, except `main()`'s broad
  backup handler and two re-exports in `__main__.py`, kept with a reasoned `noqa`. New
  `tests/test_gemini_contract.py` checks every SDK call and field the Gemini backend uses. Added
  E4.8 for the add-on image. Built by the main session after a Gemini 4 Neon plan check;
  CodeRabbit and the Neon extra pass said LGTM.

## 2026-12-06: Q1.2 Evaluation scorer (PR #24)

- [Q1.2][desk] Add `srtranslator/evaluate.py` (run as `python -m srtranslator.evaluate`) with
  `tests/test_evaluate.py`: for a source, a candidate and an optional reference SRT, report cue-count
  match, empty and untranslated cues, lines over 42 characters, cues over 17 characters per second,
  broken dialogue dashes, mixed sinä/te forms, and chrF against the reference when given; also
  write a side-by-side TSV for blind reading. Pure Python, no new runtime dependency (the add-on
  installs with `--no-deps`). Gate: `make check && make test`, with fixtures for each metric.
- Evidence: `make check && make test` (370 passed, 14 in `tests/test_evaluate.py`) and CI on
  PR #24. chrF matches sacrebleu on "abcdef"/"abcdefg" (77.57), "abcdef"/"abcxyz" (19.17),
  "a"/"ab" (55.56) and "Hei"/"Heimo" (53.35).
- Resolution: new `srtranslator/evaluate.py` (stdout summary, `--json`, blind `--tsv`) and a
  README section. Gemini built it through T3; CodeRabbit's two findings (chrF order rule, missing
  sinä/te case forms) were fixed with tests. Open P2 notes from the Claude review, for Q1.3:
  sinä/te is judged per file, not per scene, so most real files read as mixed; source cues pair
  by position, so one added or dropped cue shifts every later comparison.

## 2027-01-01: E2.4 Update CLAUDE.md to match E2.3 (PR #27)

- [E2.4][desk] Update `CLAUDE.md` (translator list and defaults) to match E2.3. Gate: `rg -n
  'deepl-scrap' CLAUDE.md` matches only what E2.3 kept. Needs: E2.3.
- **Added 2027-01-01 (owner):** the PR also sets the Gemini 3.6, 3.7 and 3.8 Flash rates in
  `srtranslator/proofread/cost.py` to $1.50 input, $7.50 output and $0.15 cached input per million
  tokens, as Google's price page lists them from 1 January 2027.
- Evidence: `make check && make test` (370 passed) and CI on PR #27; `rg -n 'deepl-scrap' CLAUDE.md`
  prints nothing.
- Resolution: `CLAUDE.md` names `deepl-api` as the only translator, and `translate_single` as the
  abstract method. Google routes `gemini-3.7-flash` to `gemini-3.8-flash`, so both carry one rate.
  The unused `PRICES_VALID_UNTIL` is gone. Built by the main session; CodeRabbit and Codex said LGTM.
  Open P2 note from Codex: no test pins the Gemini rates.

### E2: Input robustness and CLI defaults (moved from the roadmap)

- **Status:** Done; all steps (E2.1 to E2.4) are in this log.
- **Decided 2026-12-05 (owner):** `deepl-api` becomes the plain CLI's default, and `deepl-scrap`,
  `translatepy` and `pydeeplx` are removed with their dependencies. (E2.2, in the log.)
- **Checked 2026-12-06 @44865b3:** stale `CLAUDE.md` lines for E2.4: the overview (`:30`), the
  structure tree (`:105-108`), the translator list (`:155-175`), the `\N` gotcha's reason
  (`:281-282`), `keep_italics` (`:315`), the old-default gotcha (`:327`), and `translate` where the
  abstract method is `translate_single` (`:149-150`, older).

## 2027-01-01: Steering (no PR)

- Kept: the agent's decisions of 2026-12-06 for E2.3 and E4.6.
- Read on the add-on host (read-only). Translations since 2026-12-01: 10 by DeepL, 23 by
  llm-subtrans. Kept proof-read reports, all DeepL output reviewed by `claude-sonnet-5-5` at `medium`:

| Report | Cues | Applied | `too_long` | `too_fast_to_read` | Other refusals |
|---|---|---|---|---|---|
| 2026-12-06, S01E04 | 710 | 16 | 0 | 3 | 1 |
| 2026-12-06, S01E05 | 729 | 11 | 2 | 3 | 3 |
| 2026-12-07, S01E06 | 612 | 26 | 8 | 2 | 6 |
| 2026-12-15, S01E05 (another series) | 855 | 51 | 11 | 13 | 6 |

- Three more reports ended in an error before any review: an invalid API key (two on 2026-12-08) and
  too little API credit (2026-12-17).
- Growth of the 21 `too_long` corrections in characters: 2, 3, 4, 4, 6, 6, 6, 7, 7, 9, 9, 10, 11, 13,
  14, 16, 18, 19, 20, 43, 54.

## 2027-01-01: A1.2 Set the proof-read thinking level in the add-on (steering, no PR)

- [A1.2][owner] Set `SRTRANSLATOR_PROOFREAD_THINKING` in the add-on's `.env`, restart `stremio-addon`, and run one DeepL job. Gate: its
  `.proofread.json` shows the chosen level. Needs: A1.1.
- **Closed 2027-01-01 (owner):** overtaken. The add-on passes `--proofread-thinking` itself, from
  `TRANSLATE_PROOFREAD_MODEL` (default `claude-sonnet-5-5:medium`), and its kept reports show
  `thinking_level` `medium`. The variable is not set there and is not needed.

### A1: Proof-read settings in the add-on (moved from the roadmap)

- **Status:** Done; both steps (A1.1, A1.2) are in this log.
- `srtranslator-trans` inherits the add-on's environment, where `GEMINI_THINKING_LEVEL=low` is set
  for transubs; while `SRTRANSLATOR_PROOFREAD_THINKING` is unset, `default_thinking_level()`
  falls back to it (`srtranslator/proofread/backends/gemini.py:76-81`), so the add-on's
  proof-read ran at `low` until the add-on passed a level itself (A1.2).

## 2027-01-01: E4.8 Raise google-genai in the add-on (steering, no PR)

- [E4.8][owner] In the add-on, raise `google-genai` to 3.x: since E4.6 the lock here installs
  3.7.0 on Python 3.11+ (2.33.0 on 3.10), while the image runs 2.34.0. Gate: `docker exec
  stremio-addon python -c "import google.genai as g; print(g.__version__)"` prints 3.x, and one
  proof-read job writes its report. Needs: E4.6.
- **Closed 2027-01-01 (owner):** the image runs `google-genai` 3.12.0. The second half of the gate
  was waived: no kept report comes from a Gemini proof-read, because the add-on reviews with Claude.

## 2027-01-01: E1.4 Split AssFile.translate (steering, no PR)

- [E1.4][desk][batch] Split `AssFile.translate` in `srtranslator/ass_file.py` (52 statements) by phase and
  drop its marker. Gate: `make check && make test`, behaviour unchanged. Needs: E1.1.
- **Closed 2027-01-01 (owner):** overtaken. `ruff check --select PLR0915` with a limit of 50 reports
  only `main` (74 statements) and `run_proofread` (72).

## 2027-01-02: E1.1 Turn on the function-length lint (PR #29)

- [E1.1][desk][batch] Turn on Ruff `PLR0915` with `lint.pylint.max-statements = 50` in `pyproject.toml`,
  and mark the current violations `# noqa: PLR0915 -- E1.2` (`main`, `src/srtranslator/__main__.py:561`)
  and `-- E1.3` (`run_proofread`, `src/srtranslator/proofread/engine.py:129`). Gate: `make check` green, and a probe
  function with 51 statements makes `uv run ruff check` fail.
- Evidence: `make check` green (371 passed); a probe function with 51 statements failed
  `uv run ruff check` with `PLR0915 Too many statements (51 > 50)`.
- Resolution: shipped with the move to the simple-modern-uv template (v1.1.0), which turns the rule
  on. The same PR moved `srtranslator/` to `src/srtranslator/` and `CLAUDE.md` to `AGENTS.md`; older
  entries in this log keep the old paths. Two markers remain, for E1.2 and E1.3.
