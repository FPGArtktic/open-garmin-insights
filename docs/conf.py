"""Sphinx configuration for the documentation site (ADR 0026).

The site is built from the Markdown under ``docs/`` exactly as it is on GitHub: no page carries
Sphinx syntax. Two things are added at build time, in memory, and never written back:

- the navigation, as hidden tables of contents in ``index.md`` and in each guide's ``index.md``.
  The guide's chapters are taken from the numbered list in that guide's own index, so the order a
  reader sees on GitHub and on the site is one list, not two.
- links that leave the site -- into ``docs/ai/``, which is for agents and not part of the site,
  and to files outside ``docs/`` such as the README or a source file -- are pointed at the file on
  the repository host, **after checking that the file exists**, so a link to a file that is gone
  still fails the build.

The build reaches no network: no intersphinx, no link checker, nothing fetched by the theme.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
_PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
REPOSITORY = _PROJECT["project"]["urls"]["Repository"].rstrip("/")
BRANCH = "main"

project = "Open Garmin Insights"
author = "the Open Garmin Insights contributors"
copyright = "the Open Garmin Insights contributors, GPL-3.0-or-later"  # noqa: A001 - Sphinx's name
version = release = _PROJECT["project"]["version"]

extensions = ["myst_parser"]
source_suffix = {".md": "markdown"}
root_doc = "index"
language = "en"
# docs/ai/ is written for agents and is not part of the site; links into it leave the site.
exclude_patterns = ["ai/**", "_build/**"]

# GitHub gives every heading an anchor, and the documents link to fourth-level ones
# (`api.md#recipes`); at three levels such a link was reported broken.
myst_heading_anchors = 6

html_theme = "furo"
html_title = "Open Garmin Insights"
html_copy_source = False
html_show_sourcelink = False

# Section headings in the sidebar, one per table of contents.
_GUIDES = {"en": "User guide", "pl": "Przewodnik użytkownika"}
_SECTIONS: list[tuple[str, list[str], bool]] = [
    ("User guide", ["user/en/index"], False),
    ("Przewodnik użytkownika", ["user/pl/index"], False),
    (
        "For developers",
        [
            "dev/architecture",
            "dev/database",
            "dev/api",
            "dev/mcp-tools",
            "dev/design-system",
            "dev/testing",
            "dev/security",
            "dev/release",
            "dev/local-models",
            "roadmap",
        ],
        False,
    ),
    ("Decisions", ["adr/*"], True),
]

_FENCE = re.compile(r"^\s*(```|~~~)")
_INLINE_LINK = re.compile(r"(\]\()([^)\s]+)((?:\s+\"[^\"]*\")?\))")
_REFERENCE = re.compile(r"^(\s*\[[^\]]+\]:\s+)(\S+)(.*)$")
_NUMBERED_LINK = re.compile(r"^\s*\d+\.\s+\[[^\]]+\]\(([^)#\s]+)\.md\)")


def _toctree(caption: str, entries: list[str], glob: bool) -> str:
    lines = ["", "```{toctree}", ":hidden:", f":caption: {caption}"]
    if glob:
        lines.append(":glob:")
    lines.append("")
    lines.extend(f"/{entry}" for entry in entries)
    lines.extend(["```", ""])
    return "\n".join(lines)


def _guide_chapters(source: str) -> list[str]:
    """The chapters a guide's index lists, in its own order."""
    return [match.group(1) for line in source.splitlines() if (match := _NUMBERED_LINK.match(line))]


def _leaving_the_site(docname: str, target: str) -> str | None:
    """The repository URL for *target* when it points out of the site at a file that exists."""
    if "://" in target or target.startswith(("#", "mailto:")):
        return None
    path, _, anchor = target.partition("#")
    if not path:
        return None
    resolved = ((DOCS / docname).parent / path).resolve()
    inside_docs = resolved == DOCS or DOCS in resolved.parents
    for_agents = (DOCS / "ai") in resolved.parents or resolved == DOCS / "ai"
    in_the_site = inside_docs and not for_agents and not resolved.is_dir()
    if in_the_site or not resolved.exists() or ROOT not in resolved.parents:
        # A page of the site is Sphinx's to check; a target that does not exist is left as it is
        # so the build reports it.
        return None
    kind = "tree" if resolved.is_dir() else "blob"
    relative = resolved.relative_to(ROOT).as_posix()
    return f"{REPOSITORY}/{kind}/{BRANCH}/{relative}" + (f"#{anchor}" if anchor else "")


def _rewrite_links(docname: str, source: str) -> str:
    out: list[str] = []
    fenced = False
    for line in source.split("\n"):
        if _FENCE.match(line):
            fenced = not fenced
            out.append(line)
            continue
        if fenced:
            out.append(line)
            continue

        def inline(match: re.Match[str]) -> str:
            url = _leaving_the_site(docname, match.group(2))
            return match.group(0) if url is None else f"{match.group(1)}{url}{match.group(3)}"

        line = _INLINE_LINK.sub(inline, line)
        reference = _REFERENCE.match(line)
        if reference:
            url = _leaving_the_site(docname, reference.group(2))
            if url is not None:
                line = f"{reference.group(1)}{url}{reference.group(3)}"
        out.append(line)
    return "\n".join(out)


def _on_source_read(_app: Any, docname: str, source: list[str]) -> None:
    text = _rewrite_links(docname, source[0])
    if docname == root_doc:
        text += "".join(_toctree(caption, entries, glob) for caption, entries, glob in _SECTIONS)
    for code, caption in _GUIDES.items():
        if docname == f"user/{code}/index":
            chapters = [f"user/{code}/{name}" for name in _guide_chapters(text)]
            text += _toctree(caption, chapters, False)
    source[0] = text


def setup(app: Any) -> dict[str, Any]:
    app.connect("source-read", _on_source_read)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
