#!/usr/bin/env python3
"""Fail when the built frontend exceeds the performance budget.

The budget is part of the definition of done, so it is checked by a script rather than by
remembering to look. Run it after `npm --prefix frontend run build`; CI runs the same command.

Budgets come from the "Performance budget" section of the project rules:
  * initial JavaScript   <= 150 kB gzipped
  * any lazily loaded screen <= 60 kB gzipped
  * CSS                  <=  30 kB gzipped
  * fonts, all of them   <= 120 kB on the wire (woff2 is already compressed)
"""

from __future__ import annotations

import gzip
import sys
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "src" / "open_garmin_insights" / "static"

BUDGET_INITIAL_JS = 150 * 1024
BUDGET_LAZY_JS = 60 * 1024
BUDGET_CSS = 30 * 1024
BUDGET_FONTS = 120 * 1024


def gzipped_size(path: Path) -> int:
    return len(gzip.compress(path.read_bytes(), 9))


def kb(value: int) -> str:
    return f"{value / 1024:.1f} kB"


def main() -> int:
    if not STATIC.is_dir():
        print(f"no built frontend at {STATIC}", file=sys.stderr)
        print("run: npm --prefix frontend install && npm --prefix frontend run build")
        return 1

    index = STATIC / "index.html"
    entry_names: set[str] = set()
    if index.is_file():
        html = index.read_text(encoding="utf-8")
        for line in html.splitlines():
            if 'type="module"' in line and "src=" in line:
                entry_names.add(line.split('src="')[1].split('"')[0].lstrip("/"))

    failures: list[str] = []
    rows: list[tuple[str, str, str, str]] = []

    for path in sorted(STATIC.rglob("*.js")):
        relative = path.relative_to(STATIC).as_posix()
        size = gzipped_size(path)
        initial = relative in entry_names
        budget = BUDGET_INITIAL_JS if initial else BUDGET_LAZY_JS
        kind = "entry js" if initial else "screen js"
        ok = size <= budget
        rows.append((kind, relative, kb(size), kb(budget)))
        if not ok:
            failures.append(
                f"{relative} is {kb(size)} gzipped, over the {kb(budget)} {kind} budget"
            )

    css_total = sum(gzipped_size(p) for p in STATIC.rglob("*.css"))
    rows.append(("css total", "*.css", kb(css_total), kb(BUDGET_CSS)))
    if css_total > BUDGET_CSS:
        failures.append(f"CSS is {kb(css_total)} gzipped, over the {kb(BUDGET_CSS)} budget")

    font_total = sum(p.stat().st_size for p in STATIC.rglob("*.woff2"))
    rows.append(("fonts total", "*.woff2", kb(font_total), kb(BUDGET_FONTS)))
    if font_total > BUDGET_FONTS:
        failures.append(f"fonts are {kb(font_total)}, over the {kb(BUDGET_FONTS)} budget")

    width = max(len(r[1]) for r in rows) if rows else 10
    print(f"{'kind':<12} {'file':<{width}} {'size':>10} {'budget':>10}")
    for kind, name, size, budget in rows:
        print(f"{kind:<12} {name:<{width}} {size:>10} {budget:>10}")

    if failures:
        print("\nover budget:", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1

    print("\nevery bundle is within budget")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
