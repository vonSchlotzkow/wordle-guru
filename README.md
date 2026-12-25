# Wordle Guru

Assist-mode Wordle solver with a shared core library and three optional frontends: CLI (`cyclopts` + `rich`), terminal UI (`textual` + `rich`), and desktop/web GUI (`flet`).

## Installation

Install the core library only:

```bash
uv sync
```

Install one or more frontend extras:

```bash
uv sync --extra cli
uv sync --extra tui
uv sync --extra gui
uv sync --all-extras --all-groups
```

With `pip`:

```bash
pip install "wordle-guru[cli]"
pip install "wordle-guru[tui]"
pip install "wordle-guru[gui]"
```

## Run the Frontends

### CLI

```bash
uv run --extra cli wordle-guru suggest --gh regen .o.x. --top-x 10
```

### Textual TUI

```bash
uv run --extra tui wordle-guru-tui
```

### Flet GUI

Run via the console script:

```bash
uv run --extra gui wordle-guru-gui
```

Run as a desktop app via Flet CLI:

```bash
uv run --extra gui flet run
```

Run as a web app via Flet CLI:

```bash
uv run --extra gui flet run --web
```

> **Note:** Because `flet` is an optional extra (`[gui]`), `flet build` packaging commands require ensuring `flet` and any target dependencies are included in the build environment. For more details, refer to the [Flet Getting Started Guide](https://docs.flet.dev/).
