# Makefile for easy development workflows.
# See docs/development.md for docs.
# Note GitHub Actions call uv directly, not this Makefile.

.DEFAULT_GOAL := default

# Use only the checked-in uv.toml (which sets required-version and exclude-newer).
# Otherwise uv merges user- and system-level settings into uv.lock, and hardcoding
# UV_EXCLUDE_NEWER here would silently override stricter exclude-newer settings in
# uv.toml. Per-invocation overrides like `UV_EXCLUDE_NEWER="30 days" make upgrade`
# still take precedence over uv.toml.
UV_CONFIG_FILE := $(CURDIR)/uv.toml
export UV_CONFIG_FILE

# Paths for spell checking. Keep in sync with .github/workflows/ci.yml.
CODESPELL_PATHS := src tests docs README.md AGENTS.md

.PHONY: default install fmt check lint lint-check typecheck test test-one upgrade build clean

default: install fmt check

install:
	uv sync --all-extras --all-groups

# Format and auto-fix (mutates files; use locally).
fmt:
	uv run codespell --write-changes $(CODESPELL_PATHS)
	uv run ruff check --fix
	uv run ruff format

# The full gate, matching CI: lint, types, and tests (never mutates files).
check: lint-check
	uv run --locked pytest

# Lint and types only, without the tests (never mutates files, including uv.lock).
lint-check:
	uv lock --check
	uv run --locked codespell $(CODESPELL_PATHS)
	uv run --locked ruff check
	uv run --locked ruff format --check
	uv run --locked ty check

typecheck:
	uv run ty check

# Alias matching upstream simple-modern-uv naming.
lint: fmt typecheck

test:
	uv run pytest

# Run the tests matching a name, for example: make test-one PATTERN=main
# The pattern goes through the environment, so make and the shell never run it as code.
unexport PATTERN
test-one: export TEST_PATTERN := $(value PATTERN)
test-one:
	@test -n "$$TEST_PATTERN" || { echo "usage: make test-one PATTERN=<name>" >&2; exit 2; }
	uv run pytest -k "$$TEST_PATTERN"

upgrade:
	uv sync --upgrade --all-extras --all-groups

build: install
	uv build --no-build-isolation

clean:
	-rm -rf dist/
	-rm -rf *.egg-info/
	-rm -rf .pytest_cache/
	-rm -rf .ruff_cache/
	-rm -rf .mypy_cache/
	-rm -rf .venv/
	-find . -type d -name "__pycache__" -exec rm -rf {} +
