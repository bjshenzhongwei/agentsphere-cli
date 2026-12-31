import re
from pathlib import Path

import click

from agentsphere_cli import __version__
from agentsphere_cli.main import cli


ROOT = Path(__file__).resolve().parents[1]
GUIDES = (ROOT / "docs" / "user-guide.md", ROOT / "docs" / "user-guide.en.md")
MARKDOWN_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def _public_command_paths():
    paths = []

    def walk(command, path, root=False):
        if not root:
            paths.append(" ".join(path))
        if isinstance(command, click.Group):
            for name, child in command.commands.items():
                walk(child, [*path, name])

    walk(cli, ["ags"], root=True)
    return paths


def _public_option_names():
    options = set()

    def walk(command):
        if isinstance(command, click.Group):
            for child in command.commands.values():
                walk(child)
        for parameter in command.params:
            if isinstance(parameter, click.Option):
                options.update(parameter.opts)
                options.update(parameter.secondary_opts)

    walk(cli)
    return {option for option in options if option.startswith("--") and option != "--help"}


def test_bilingual_documents_exist_and_cross_link():
    pairs = {
        "README.md": "README.en.md",
        "README.en.md": "README.md",
        "AGENTS.md": "AGENTS.zh.md",
        "AGENTS.zh.md": "AGENTS.md",
        "docs/user-guide.md": "user-guide.en.md",
        "docs/user-guide.en.md": "user-guide.md",
    }
    for source, target in pairs.items():
        path = ROOT / source
        assert path.is_file(), source
        assert target in path.read_text(encoding="utf-8"), f"{source} is missing {target}"


def test_both_user_guides_document_every_public_command():
    paths = _public_command_paths()
    for guide in GUIDES:
        text = guide.read_text(encoding="utf-8")
        missing = [path for path in paths if path not in text]
        assert not missing, f"{guide.name} is missing: {missing}"


def test_both_user_guides_document_every_long_option():
    options = _public_option_names()
    for guide in GUIDES:
        text = guide.read_text(encoding="utf-8")
        missing = [option for option in options if option not in text]
        assert not missing, f"{guide.name} is missing: {missing}"


def test_both_user_guides_use_current_version():
    expected = f'"Version": "{__version__}"'
    for guide in GUIDES:
        text = guide.read_text(encoding="utf-8")
        assert expected in text


def test_markdown_local_links_resolve():
    documents = [
        ROOT / "README.md",
        ROOT / "README.en.md",
        ROOT / "AGENTS.md",
        ROOT / "AGENTS.zh.md",
        *GUIDES,
    ]
    for document in documents:
        text = document.read_text(encoding="utf-8")
        for target in MARKDOWN_LINK_RE.findall(text):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            relative = target.split("#", 1)[0]
            assert (document.parent / relative).exists(), f"{document.name}: {target}"
