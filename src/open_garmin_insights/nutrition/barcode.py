"""One barcode, however it was spelled: the canonical form, in Python and in SQL.

The Open Food Facts dump writes every code zero-padded to 8 or 13 characters (``0737628064502``)
while a person scanning a UPC-A packet types 12 (``737628064502``), and ADR 0017 stores the barcode
as typed. So the same product arrives under two spellings, and comparing them for equality would
make it two products. GS1 makes GTIN-8, -12 and -13 comparable by left-padding to 14 digits, and
that is the canonical form here.

**A code longer than 14 digits is refused, not padded.** DuckDB's ``lpad`` truncates a longer
string to the width asked for -- ``lpad('123456789012345', 14, '0')`` answers ``12345678901234``
-- so padding without the length check would fold two products into one key without a word.

The rule exists twice, once for a value in Python and once for a column in SQL, because a dump of
five million rows cannot pass through Python row by row. The test suite holds the two to the same
answers. See ``docs/adr/0018-the-open-food-facts-dump.md``.

Describes: this module.
"""

from __future__ import annotations

import re

#: GTIN-14, the longest barcode GS1 defines and the width every shorter one is padded to.
WIDTH = 14

#: Exactly the characters Python's ``str.strip()`` removes, as a regular-expression class body.
#: SQL's ``trim()`` removes spaces only, and the importer's reference path is Python, so the SQL
#: side spells Python's set out rather than approximating it. A test compares the two over every
#: character Python calls whitespace.
WHITESPACE_CLASS = (
    r"\t\n\x{0B}\f\r\x{1C}-\x{1F} \x{85}\x{A0}\x{1680}\x{2000}-\x{200A}"
    r"\x{2028}\x{2029}\x{202F}\x{205F}\x{3000}"
)

_DIGITS = re.compile(r"[0-9]+")


def stripped_sql(expression: str) -> str:
    """SQL for *expression* with leading and trailing whitespace removed, as ``str.strip()``."""
    whitespace = f"[{WHITESPACE_CLASS}]"
    return f"regexp_replace({expression}, '^{whitespace}+|{whitespace}+$', '', 'g')"


def readable_sql(expression: str) -> str:
    """SQL that is true when *expression* holds anything but whitespace, as ``bool(s.strip())``."""
    return f"coalesce(regexp_matches({expression}, '[^{WHITESPACE_CLASS}]'), false)"


def canonical_barcode(code: object) -> str | None:
    """*code* as 14 digits, or ``None`` when it is not a barcode that can be compared.

    Refused: anything that is not a string, anything with a character other than an ASCII digit
    once surrounding whitespace is gone, a code of nothing but zeros, and a code longer than 14
    digits once its leading zeros are gone.
    """
    if not isinstance(code, str):
        return None
    text = code.strip()
    if not _DIGITS.fullmatch(text):
        return None
    significant = text.lstrip("0")
    if not significant or len(significant) > WIDTH:
        return None
    return significant.rjust(WIDTH, "0")


def canonical_barcode_sql(expression: str) -> str:
    """SQL computing :func:`canonical_barcode` of the column or expression *expression*."""
    text = stripped_sql(expression)
    significant = f"ltrim({text}, '0')"
    return (
        f"CASE WHEN regexp_full_match({text}, '[0-9]+') "
        f"AND length({significant}) BETWEEN 1 AND {WIDTH} "
        f"THEN lpad({significant}, {WIDTH}, '0') END"
    )


__all__ = [
    "WHITESPACE_CLASS",
    "WIDTH",
    "canonical_barcode",
    "canonical_barcode_sql",
    "readable_sql",
    "stripped_sql",
]
