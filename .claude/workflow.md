# Workflow contract

What `/ship`, `/ship:roadmap-next` and `/ship:roadmap-init` need to know about this repository. The schema,
with every key and section, is `~/.claude/skills/ship/reference/contract.md`. Keep every `##` heading
exactly as written: the skills look sections up by name. A missing section, or one whose body is `none`,
turns that part off. A diff that touches this file is always Tier 2.

## Settings

```
contract:       1.2
repo:           tinof/SRTranslator
base:           master
merge:          squash
branch:         <type>/<id>-<slug>
roadmap:        ROADMAP.md
roadmap-log:    docs/ROADMAP_LOG.md
roadmap-memory: on
push-roadmap:   no
docs-prefix:    "docs(roadmap): "
gate:           make check && make test
gate-focused:   uv run pytest -q -k '<pattern>'
gate-fallback:  none
gate-skip:      'ROADMAP.md' 'README.md' 'docs/**'
ci:             pr-checks
logic:          'srtranslator/**' 'scripts/**'
tests:          'tests/**'
self-check:     none
review-surfaces: exec
self-review:    allowed
```

- With `merge: squash` the PR body becomes the commit body: follow the PR body format in `~/.claude/CLAUDE.md` (no headings or checklists, no hard wrap).

## Gates

none

## Tier 2 paths

```
srtranslator/trans_cli.py
srtranslator/proofread/report.py
pyproject.toml
uv.lock
.github/workflows/**
AGENTS.md
CLAUDE.md
.claude/**
.agents/**
```

`trans_cli.py` and `proofread/report.py` are the Stremio add-on's interface: its `-s`/`-l` flags, exit status, `<name>.<lang>.srt` output name and the `*.proofread.json` report. `pyproject.toml` and `uv.lock` matter because the add-on installs this package with `--no-deps`, so a new runtime dependency breaks its import unless the add-on image already has it. The rest is CI and agent configuration.

## Routing

default

## Testing rules

- Tests never call DeepL or Gemini. Use a fake translator for DeepL and `srtranslator/proofread/backends/fake.py` for the proof-read. A run against the live APIs is an `owner` step with the `deepl` or `gemini` tag.
- Guards in `srtranslator/proofread/guards.py` recompute every fact themselves; a test of a guard feeds it the model output it must reject, not a mocked verdict.
- A change to `srtranslator-trans` output, flags or exit status needs a test in `tests/test_cli_deepl.py`, because the add-on depends on them.

## Size limits

- `python`: files '*.py'; file 800; function 50 by `ruff PLR0915`; item E1.
- `claude-md`: files 'CLAUDE.md'; file 8000 bytes; item E1.
- `roadmap`: files 'ROADMAP.md'; file 48000 bytes; item E1.

## Probes

- `deepl-key: test -n "$DEEPL_API_KEY" && echo "DEEPL_API_KEY is set"` A live DeepL run can authenticate.
- `gemini-creds: test -n "${GEMINI_API_KEY}${GOOGLE_API_KEY}${GOOGLE_CLOUD_PROJECT}${VERTEX_PROJECT}" && echo "Gemini credentials are set"` A live proof-read run can authenticate.

## Tags

- `deepl`: needs probe `deepl-key`
- `gemini`: needs probe `gemini-creds`

## Readiness rules

none

## Material

- `/home/ubuntu/srtranslator-eval`: the evaluation set (English sources, professional Finnish references where they exist, and every scored output), created by Q1.1.

## Branching

- Types: `feat/`, `fix/`, `docs/`, `chore/`, `refactor/`.
- Sharing rule: none; every step has its own branch.

## Release

none

## Unattended

none

## Codex notes

- `uv run` needs the network on first use. Codex's read-only sandbox cannot run the gate; it reads the code.
- The Stremio add-on (`/home/ubuntu/stremio-subtitles-add-on`) lies outside this repo. Its use of `srtranslator-trans` is described in `AGENTS.md`, "Used by the Stremio subtitles add-on".

## Reminders

- The add-on bind-mounts this checkout (`/home/ubuntu/SRTranslator` is a symlink to it) and installs it editable, so every `srtranslator-trans` job runs whatever branch is checked out here, at once and without a restart. Switch back to `master` after branch work, and do not leave a half-built branch checked out (E3.1 removes this coupling).
- Keep the `srtranslator-trans` interface stable: `-s`, `-l`, the exit status, `<name>.<lang>.srt` and the `*.proofread.json` report.

## Notes

Settings follow the add-on's contract (`tinof/stremio-subtitles-add-on`), where the owner chose `self-review: allowed` for speed on hobby projects. The gate is `make check && make test` (ruff, ruff format, basedpyright, pytest; about 10 s). CI runs the same on every PR to `master`, on Python 3.10 to 3.12.

Release is `none`: the package is not published; the add-on installs it from this checkout. `Unattended` is `none`: the repo deploys nothing itself, and no step is a pure move.

`CLAUDE.md` is the real file and `AGENTS.md` a symlink to it (since 2026-11-05), so Codex and Claude read the same text. The owner chose the 8,000-byte `AGENTS.md` budget for it on 2026-11-05; the bullet names `CLAUDE.md` because a budget on the symlink would measure the link, not the text. E1.5 trims it.
