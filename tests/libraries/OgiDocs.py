"""Robot keyword library for the documentation tree.

Returns plain data about the documents; the suite does the asserting. Nothing
here imports the application, so it stays fast and cannot touch user data.

Describes: docs/.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
GUIDE = REPO / "docs" / "user"
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")

#: Which screen each guide chapter is about, as a key in the interface's ``nav`` block.
#:
#: Only the chapters that describe one screen. Installation, first start, privacy and the
#: index are about the application rather than a screen, and the Open Food Facts chapter
#: lives inside the diary's.
CHAPTER_SCREEN = {
    "nutrition.md": "nutrition",
    "recovery.md": "recovery",
    "weight.md": "weight",
    "fasting.md": "fasting",
    "settings.md": "settings",
    "assistant.md": "assistant",
    "overview.md": "overview",
    "charts.md": "charts",
    "activities.md": "activities",
    "upload.md": "data",
    "backup.md": "data",
    "export.md": "data",
    "watch.md": "data",
}


class OgiDocs:
    """Reads the documentation tree the way a reader would."""

    ROBOT_LIBRARY_SCOPE = "GLOBAL"

    def list_guide_files(self, language: str) -> list[str]:
        """File names of one language's user guide, sorted."""
        folder = GUIDE / language
        return sorted(path.name for path in folder.glob("*.md"))

    def get_guide_heading_shape(self, language: str, name: str) -> list[int]:
        """The heading levels of one guide page, in order.

        Levels, not text: the two languages must share a structure, and their
        headings are translated, so comparing the words would be wrong.
        """
        text = (GUIDE / language / name).read_text(encoding="utf-8")
        return [len(match.group(1)) for line in text.splitlines() if (match := HEADING.match(line))]

    def count_guide_tables(self, language: str, name: str) -> int:
        """How many table header separators a guide page has."""
        text = (GUIDE / language / name).read_text(encoding="utf-8")
        return sum(1 for line in text.splitlines() if re.match(r"^\|[\s\-|]+\|$", line))

    def list_documents_linked_from(self, document: str) -> list[str]:
        """Relative Markdown links of a document that point at a local file."""
        path = REPO / document
        text = path.read_text(encoding="utf-8")
        links = re.findall(r"\[[^\]]*\]\(([^)]+)\)", text)
        return [link for link in links if not link.startswith(("http://", "https://", "#"))]

    def find_broken_links(self, document: str) -> list[str]:
        """Links of *document* whose target does not exist."""
        base = (REPO / document).parent
        broken = []
        for link in self.list_documents_linked_from(document):
            target = link.split("#", 1)[0]
            if target and not (base / target).exists():
                broken.append(link)
        return broken

    def list_markdown_documents(self) -> list[str]:
        """Every tracked Markdown document, as a repository-relative path."""
        out = subprocess.run(
            ["git", "ls-files", "*.md"],
            cwd=REPO,
            capture_output=True,
            text=True,
            check=True,
        )
        return sorted(line for line in out.stdout.splitlines() if line)

    def endpoints_missing_from_the_table(self) -> list[str]:
        """Routes the application serves that `docs/dev/api.md` does not list.

        Read from the generated OpenAPI document, which is the contract, and compared with the
        table a person reads. The table had fallen behind once already: the whole nutrition
        family was absent from it for as long as it existed, and only someone counting rows
        would ever have noticed.

        Returns both directions as one list, each entry saying which way it is wrong, because a
        row for a route that no longer exists misleads exactly as much as a missing one.
        """
        import os
        import tempfile

        directory = tempfile.mkdtemp()
        os.environ.setdefault("OGI_DATA_DIR", directory)
        os.environ.setdefault("OGI_DOCUMENTS_DIR", directory)
        from open_garmin_insights.app import create_app
        from open_garmin_insights.config import load_settings
        from open_garmin_insights.db import Database

        database = Database.in_memory()
        database.migrate()
        try:
            document = create_app(database=database, settings=load_settings()).openapi()
        finally:
            database.close()
        served = {
            f"{method.upper()} {path}"
            for path, operations in document["paths"].items()
            for method in operations
        }

        text = (Path(__file__).resolve().parents[2] / "docs" / "dev" / "api.md").read_text(
            encoding="utf-8"
        )
        table = text.split("## Endpoints", 1)[1].split("\n\nEvery route the application", 1)[0]
        listed = set()
        for line in table.split("\n"):
            cells = [cell.strip() for cell in line.split("|")]
            if len(cells) >= 4 and cells[2].startswith("`/api"):
                listed.add(f"{cells[1]} {cells[2].strip('`')}")
        return sorted(
            [f"not in the table: {route}" for route in served - listed]
            + [f"in the table but not served: {route}" for route in listed - served]
        )

    def check_generated_documentation(self) -> dict[str, object]:
        """Run the generator in --check mode and report how it went."""
        out = subprocess.run(
            [sys.executable, "scripts/generate_docs.py", "--check"],
            cwd=REPO,
            capture_output=True,
            text=True,
            check=False,
        )
        return {
            "returncode": out.returncode,
            "stdout": out.stdout,
            "stderr": out.stderr,
        }

    def the_python_version(self) -> list[int]:
        """The running interpreter's major and minor version, as ``[3, 13]``.

        The ``docs`` group installs on Python 3.13 and later only (ADR 0034), so the site's build
        is skipped by version: a 3.13 install that lost Sphinx must fail, not skip.
        """
        return list(sys.version_info[:2])

    def build_the_documentation_site(self, out_dir: str) -> dict[str, object]:
        """Build the documentation site from ``docs/`` into *out_dir*, warnings as errors.

        The same command a person runs (ADR 0026). Every warning is returned, so a failure names
        the page and the link rather than only an exit code.
        """
        out = subprocess.run(
            [
                *(sys.executable, "-m", "sphinx", "-W", "--keep-going", "-E", "-q", "-b", "html"),
                str(REPO / "docs"),
                str(out_dir),
            ],
            cwd=REPO,
            capture_output=True,
            text=True,
            check=False,
        )
        pages = sorted(
            path.relative_to(out_dir).as_posix()
            for path in Path(out_dir).rglob("*.html")
            if not path.name.startswith(("genindex", "search"))
        )
        return {
            "returncode": out.returncode,
            "warnings": [line for line in out.stderr.splitlines() if line.strip()],
            "pages": pages,
        }

    def pages_the_site_should_have(self) -> list[str]:
        """Every Markdown page under ``docs/`` but ``docs/ai/``, as the site would name it."""
        docs = REPO / "docs"
        return sorted(
            path.relative_to(docs).with_suffix(".html").as_posix()
            for path in docs.rglob("*.md")
            if "ai" not in path.relative_to(docs).parts[:1]
        )

    def where_the_site_sends_a_link(self, document: str, target: str) -> str:
        """The link the site writes for *target* on *document* (a path under ``docs/``).

        The page's own link when it stays in the site; the repository URL when it leaves the
        site for a file that exists; unchanged otherwise, so the build reports it.
        """
        spec = importlib.util.spec_from_file_location("ogi_docs_conf", REPO / "docs" / "conf.py")
        assert spec is not None and spec.loader is not None
        conf = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(conf)
        docname = Path(document).with_suffix("").as_posix()
        written = conf._rewrite_links(docname, f"[x]({target})")
        return written[len("[x](") : -1]

    def chapters_that_name_their_screen_wrongly(self, language: str) -> list[str]:
        """Chapters that never call their screen what the interface calls it.

        A guide that tells the reader to open a menu item which is not there is worse than
        one that says nothing: the Polish diary chapter said "Żywienie" through six commits
        while the menu said "Dieta", and nobody reading English could see it.

        The label is read from the interface's own ``nav`` block, so this cannot drift: a
        screen renamed in ``i18n`` makes every chapter about it fail until the words follow.
        Bare presence is enough -- the chapters vary in whether they bold the name, and that
        is a style question, not a correctness one.
        """
        labels = json.loads(
            (REPO / "frontend" / "src" / "lib" / "i18n" / f"{language}.json").read_text(
                encoding="utf-8"
            )
        )["nav"]
        wrong = []
        for chapter, key in sorted(CHAPTER_SCREEN.items()):
            page = GUIDE / language / chapter
            if not page.exists():
                continue
            if labels[key] not in page.read_text(encoding="utf-8"):
                wrong.append(f"{chapter} never says {labels[key]!r}")
        return wrong
