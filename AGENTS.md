# Repository Guidelines

[简体中文](AGENTS.zh.md)

## Project Structure & Module Organization

`src/agentsphere_cli/` contains the Python package. Click commands live in `commands/`, while `api/` holds the HTTP client and sandbox request helpers. Configuration, output formatting, region metadata, errors, and terminal handling are separate modules at the package root. Tests are in `tests/`, with one `test_<area>.py` file per feature. Root-level `install.sh`, `uninstall.sh`, and their PowerShell counterparts manage installation; `.github/workflows/` contains CI and release automation.

## Build, Test, and Development Commands

Use Python 3.11 or newer and `uv`:

```bash
uv sync --extra login                       # Install development and login dependencies
uv run pytest -q                            # Run the full test suite
uv run pytest tests/test_cli.py -q          # Run one test module
uv run ags --help                           # Run the CLI from the checkout
uv build                                    # Build wheel and source distributions in dist/
```

There is no configured formatter or linter. Keep generated files and credentials out of commits.

## Coding Style & Naming Conventions

Follow PEP 8: four-space indentation, sorted import groups, and two blank lines between top-level definitions. Use `snake_case` for modules, functions, and variables, `PascalCase` for classes, and a leading underscore for private helpers. Add type annotations where they clarify interfaces. Preserve existing Chinese user-facing messages and JSON output shapes unless a change explicitly updates that contract. Keep new dependencies in `pyproject.toml` and refresh `uv.lock`. Quote variables in Bash and PowerShell scripts.

## Testing Guidelines

Name tests `tests/test_<area>.py` and functions `test_<behavior>`. Use `tmp_path`, `monkeypatch`, Click's `CliRunner`, and mocked HTTP transports or fake clients. Never depend on live AgentSphere access or real credentials. Add regression tests for bug fixes and cover output, errors, and edge cases. CI runs on Linux and Windows with Python 3.13, so avoid platform-specific assumptions. There is no coverage threshold; the required checks are `uv sync --extra login`, `uv run pytest -q`, and `uv build`.

## Commit & Pull Request Guidelines

Write concise, imperative commit summaries; conventional forms such as `fix: keep interactive terminal prompts visible` are used in history. Pull requests should explain the problem and behavior change, list validation performed, and link related issues. Document public CLI or installer changes in `README.md` and include before/after output when it helps reviewers. Keep changes focused and confirm CI passes on both operating systems. Releases are published from `v*` tags, so do not create or move release tags without maintainer coordination.
