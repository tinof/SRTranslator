# Installing uv and Python

This project is set up to use [**uv**](https://docs.astral.sh/uv/), the new package
manager for Python. `uv` replaces traditional use of `pyenv`, `pipx`, `poetry`, `pip`,
etc. This is a quick cheat sheet on that:

On macOS or Linux, if you don’t have `uv` installed, a quick way to install it:

```shell
curl -LsSf https://astral.sh/uv/install.sh | sh
```

On macOS, if you prefer [brew](https://brew.sh/), you can install or upgrade uv with:

```shell
brew update
brew install uv
```

See [uv’s docs](https://docs.astral.sh/uv/getting-started/installation/) for more
installation methods and platforms.

Now you can use uv to install a current Python environment:

```shell
uv python install 3.15 # Or pick another version (3.12–3.15).
```

## Global Tools

Since you have `uv` installed, you do not need `pipx` or `brew` for Python CLI tools.
Install global tools directly with `uv tool`:

```shell
uv tool install ruff
uv tool install httpie
uv tool list               # show installed tools
uv tool upgrade <tool>     # upgrade one tool
uvx <tool>                 # run a tool once without installing it
```

<!-- This document follows common-doc-guidelines.md.
See github.com/jlevy/practical-prose and review guidelines before editing.
-->
