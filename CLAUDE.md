@AGENTS.md

<!-- Claude Code reads CLAUDE.md rather than AGENTS.md; the @AGENTS.md line above
imports it so both stay in sync. Add any Claude-specific instructions below. -->

## Claude Code

- `.claude/settings.json` pre-approves the read-only and routine project commands
  (`make install|fmt|check|test|build`, `uv run pytest|ruff|ty check`). Adding
  dependencies (`uv add`) still asks first, so new packages get a human look.
- For Python code intelligence, use a plugin that runs `ty server`. It reads the same
  `[tool.ty]` settings in `pyproject.toml` as `make check`. The plugin may run a
  globally installed ty; if its errors differ from `make check`, compare `ty --version`
  with `uv run ty --version`. Start the session in the project root and run
  `make install` first: without `.venv`, imports of dependencies do not resolve.
- In cloud sessions, `.claude/hooks/session-start.sh` installs the pinned uv and runs
  `make install`, so checks and tests work right away.
- Put personal overrides in `.claude/settings.local.json` (gitignored).
