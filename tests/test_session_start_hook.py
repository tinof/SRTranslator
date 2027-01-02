"""The cloud-session hook leaves the uv it found on PATH for later commands."""

import os
import subprocess
from pathlib import Path

HOOK = Path(__file__).parent.parent / ".claude" / "hooks" / "session-start.sh"


def test_a_uv_in_the_cargo_directory_stays_on_path_after_the_hook(tmp_path: Path) -> None:
    home = tmp_path / "home"
    cargo_bin = home / ".cargo" / "bin"
    cargo_bin.mkdir(parents=True)
    uv = cargo_bin / "uv"
    uv.write_text("#!/bin/sh\necho 'uv 0.13.10'\n", encoding="utf-8")
    uv.chmod(0o755)
    project = tmp_path / "project"  # no git repository, so the hook installs nothing
    project.mkdir()
    env_file = tmp_path / "env"
    env = {
        "HOME": str(home),
        "PATH": "/usr/bin:/bin",
        "CLAUDE_CODE_REMOTE": "true",
        "CLAUDE_PROJECT_DIR": str(project),
        "CLAUDE_ENV_FILE": str(env_file),
        "GIT_CEILING_DIRECTORIES": str(tmp_path),
    }
    hook = subprocess.run(["bash", str(HOOK)], env=env, capture_output=True, text=True, check=True)
    assert "Installing uv" not in hook.stdout

    later = subprocess.run(
        ["bash", "-c", f'. "{env_file}"; printf %s "$PATH"'],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert str(cargo_bin) in later.stdout.split(os.pathsep)
