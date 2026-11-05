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
