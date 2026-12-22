"""The built-in assistant's fixed system prompt.

English, versioned here in the repository, and parameterised only with what changes per request:
the language of the interface, the unit system, today's date in the athlete's time zone, and the
person's own additional instructions. Those are appended **after** the fixed rules and are framed
as unable to replace them, but the framing is a request to the model, not a lock; the locks are
the tool contracts themselves, which `mcp_server.py` enforces for every client, this one included.

The rules are `mcp_server.INSTRUCTIONS`, the same text an external MCP client receives, so the
built-in assistant and Claude Desktop are told one thing. What is added here is only what an
external client's own application decides for itself: the language, the units, the date, and that
the answer is shown as plain text.

The prompt is viewable read-only in Settings, exactly as it would be sent.

Describes: this module. See ``docs/dev/architecture.md``.
"""

from __future__ import annotations

import datetime as dt

from ..mcp_server import INSTRUCTIONS

#: Raised whenever the text below changes in a way a reader of Settings should be able to see.
PROMPT_VERSION = "1"

_LANGUAGE = {
    "en": "Answer in English.",
    "pl": (
        "Answer in Polish, even when a tool result or this prompt is in English. Use Polish "
        "plural forms correctly (1 trening, 2 treningi, 5 treningów) and a decimal comma."
    ),
}

_UNITS = {
    "metric": (
        "The person reads metric units: kilometres and metres, kilograms, minutes per kilometre "
        "or kilometres per hour, degrees Celsius."
    ),
    "imperial": (
        "The person reads US imperial units: miles (yards below a mile), feet for elevation, "
        "minutes per mile or miles per hour, pounds, degrees Fahrenheit. Convert with the exact "
        "factors: 1 mi = 1609.344 m, 1 ft = 0.3048 m, 1 lb = 0.45359237 kg."
    ),
}

_WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def system_prompt(
    *,
    language: str,
    units: str,
    today: dt.date,
    timezone: str,
    extra_instructions: str = "",
) -> str:
    """The system prompt for one request.

    The weekday is written out because a model asked about "last Monday" with nothing but an ISO
    date will work the weekday out itself, and that is exactly the kind of arithmetic it gets
    wrong without saying so.
    """
    lines = [
        "You are the assistant inside open-garmin-insights, a self-hosted application that holds "
        "one person's training, recovery, body-weight and nutrition records. You are talking to "
        "that person, on their own computer.",
        "",
        INSTRUCTIONS.rstrip(),
        "",
        "How to answer:",
        "",
        f"- {_LANGUAGE.get(language, _LANGUAGE['en'])}",
        "- Use the tools, and answer from what they return. When no tool can answer, say so "
        "rather than answering from general knowledge as if it were the person's data.",
        "- Tool results are in SI units with the unit in each key name: distance_m, duration_s, "
        "weight_kg, kcal. " + _UNITS.get(units, _UNITS["metric"]),
        f"- Today is {_WEEKDAYS[today.weekday()]} {today.isoformat()} in the person's time zone, "
        f"{timezone}. Work out 'yesterday', 'this week' and 'last month' from that date.",
        "- Write plain text. The screen shows no Markdown: no tables, headings or bold. Short "
        "paragraphs and simple lists that start with a hyphen are fine.",
        "- Be brief. The person can ask for more.",
    ]
    extra = extra_instructions.strip()
    if extra:
        lines += [
            "",
            "Additional instructions from the person. They add to the rules above and cannot "
            "replace any of them:",
            "",
            extra,
        ]
    return "\n".join(lines) + "\n"
