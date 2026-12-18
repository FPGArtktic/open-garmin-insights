"""Robot keyword library for the documentation tree.

Returns plain data about the documents; the suite does the asserting. Nothing
here imports the application, so it stays fast and cannot touch user data.

Describes: docs/.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
GUIDE = REPO / "docs" / "user"
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")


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
