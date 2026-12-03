"""MkDocs hook: writes the command line reference from the argparse parser of Hulotte.

The page reference/cli.md holds the marker below; the hook replaces it with the help of every command, so the
reference cannot drift from the code.
"""

import argparse
import os
import sys
from pathlib import Path

MARKER = "<!-- cli-reference -->"
SOURCES = str(Path(__file__).resolve().parents[2] / "src")


def _subcommands(parser: argparse.ArgumentParser):
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return action.choices
    return {}


def _sections(parser: argparse.ArgumentParser, words: list[str], level: int):
    title = " ".join(words)
    lines = [f"{'#' * level} `{title}`", "", "```text", parser.format_help().rstrip(), "```", ""]
    for name, child in _subcommands(parser).items():
        lines += _sections(child, words + [name], min(level + 1, 4))
    return lines


def cli_reference() -> str:
    os.environ["COLUMNS"] = "110"       # stable line wrapping
    os.environ["NO_COLOR"] = "1"
    if SOURCES not in sys.path:         # MkDocs resets sys.path after loading the hooks
        sys.path.insert(0, SOURCES)
    from hulotte.cli import build_parser

    return "\n".join(_sections(build_parser(), ["hulotte"], 2))


def on_page_markdown(markdown, page, **kwargs):
    if MARKER in markdown:
        return markdown.replace(MARKER, cli_reference())
    return markdown
