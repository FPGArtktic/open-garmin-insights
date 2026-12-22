"""Open Food Facts: barcode lookup and search by name, and the rules a figure must pass.

Everything here goes through ``http.py``, so offline mode blocks it without this module
knowing how. Nothing here writes a figure the service did not state, and nothing here accepts
one that cannot be true: the checks in `figures_from` are the whole reason this module exists
rather than the call being made from a router.

Measured against the live service on 2026-12-22 rather than taken from its documentation, which
disagreed with it on two points that decide the code. See ``docs/adr/0017-open-food-facts.md``.

Describes: this module. See ``docs/dev/api.md`` and ``docs/dev/database.md``.
"""

from __future__ import annotations

import datetime as dt
import logging
import time
from collections import deque
from collections.abc import Callable, Mapping
from typing import Any, Literal

import httpx

from ..db import Database
from ..http import HttpClient, OfflineModeError
from .diary import FOOD_COLUMNS, _last, food_by_ean

logger = logging.getLogger(__name__)

#: Where a product is read from. The service recommends v3 and calls v2 deprecated.
PRODUCT_BASE = "https://world.openfoodfacts.org/api/v3/product"

#: Search by name is a different service on a different host: the v2 API has no full-text
#: search, and the legacy ``/cgi/search.pl`` answered 503 behind an account wall when this was
#: measured, so it is not a path an anonymous self-hosted application can take.
SEARCH_URL = "https://search.openfoodfacts.org/search"

#: The service's own published limits, per IP address. Honoured here rather than discovered the
#: hard way: 15 product reads a minute and 10 searches.
RATE_LIMITS: Mapping[str, int] = {"product": 15, "search": 10}

#: How many candidates a search asks for. A pick list, not a report, and every request counts
#: against ten a minute.
SEARCH_LIMIT = 20

#: Nothing edible carries more energy per 100 g than pure fat, which is 900 kcal, and no 100 g
#: of anything contains more than 100 g of one macronutrient. Both bounds are physics rather
#: than taste, and both are needed: measured over 2858 complete products in the published dump,
#: 7 claimed more than 900 kcal per 100 g (the worst 4590) and 22 claimed over 100 g of a
#: macronutrient in 100 g (the worst 510 g of fat). Those are a serving size the service could
#: not parse, not a measurement, and storing one would put a false figure in the diary for ever.
MAX_KCAL_100G = 900.0
MAX_GRAMS_100G = 100.0

#: The nutrient each column is read from. One vocabulary for both sources: the API spells it
#: ``energy-kcal_100g`` and the published dump carries ``name = 'energy-kcal'`` with its own
#: ``100g`` field, so the names below are the part they share.
REQUIRED_NUTRIENTS: Mapping[str, str] = {
    "kcal_100g": "energy-kcal",
    "protein_100g": "proteins",
    "carbs_100g": "carbohydrates",
    "fat_100g": "fat",
}

#: Read when present, left null when not. The schema allows null for each of these, so an
#: absent one is recorded as unknown rather than as zero.
OPTIONAL_NUTRIENTS: Mapping[str, str] = {
    "sugars_100g": "sugars",
    "saturated_fat_100g": "saturated-fat",
    "fiber_100g": "fiber",
    "salt_100g": "salt",
}

#: Asked for by name, so the answer is a few kilobytes instead of fifty. An absent field is
#: simply missing from the answer; asking for one costs nothing.
PRODUCT_FIELDS = "code,product_name,brands,quantity,serving_quantity,nutriments"

#: Every code this module can fail with.
#:
#: Declared rather than left to be found, as ``discovery.py`` and ``schedule.py`` declare theirs:
#: the parity test reads error codes out of the source by looking for ``detail="..."`` literals,
#: and a code that reaches the API through a variable is invisible to it.
OFF_CODES: frozenset[str] = frozenset(
    {
        "off_is_offline",
        "off_product_has_no_name",
        "off_product_incomplete",
        "off_product_not_found",
        "off_rate_limited",
        "off_unreachable",
    }
)


class OffError(RuntimeError):
    """Open Food Facts could not be asked, or what it answered cannot be stored.

    The string starts with the code, because the code is the contract -- it is what the API
    returns and what the interface translates -- while the rest is for whoever reads the log.
    A message without the code in front of it makes a log line that cannot be matched against
    the sentence the user was shown.
    """

    def __init__(self, code: str, message: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {message}" if message else code)


class RateLimiter:
    """Keeps this application inside the service's published limits.

    **It refuses rather than sleeps.** One process owns the database, so a request that slept
    four seconds would hold a worker for four seconds; and a person who is told to wait knows
    what happened, while a request that silently takes four seconds looks broken. The caller
    gets ``off_rate_limited`` and how long is left.

    The clock is injected so a test can prove the limit without waiting a minute for it.
    """

    def __init__(
        self,
        limits: Mapping[str, int] = RATE_LIMITS,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limits = dict(limits)
        self._clock = clock
        self._taken: dict[str, deque[float]] = {bucket: deque() for bucket in self._limits}

    def _prune(self, bucket: str) -> deque[float]:
        taken = self._taken.setdefault(bucket, deque())
        cutoff = self._clock() - 60.0
        while taken and taken[0] <= cutoff:
            taken.popleft()
        return taken

    def wait_s(self, bucket: str) -> float:
        """Seconds until *bucket* would allow another request; zero when it would allow one now."""
        limit = self._limits.get(bucket)
        if limit is None:  # pragma: no cover - every caller names a declared bucket
            return 0.0
        taken = self._prune(bucket)
        if len(taken) < limit:
            return 0.0
        return max(0.0, taken[0] + 60.0 - self._clock())

    def take(self, bucket: str) -> None:
        """Record one request against *bucket*, or raise when that would exceed the limit."""
        waiting = self.wait_s(bucket)
        if waiting > 0.0:
            raise OffError(
                "off_rate_limited",
                f"{bucket}: {self._limits[bucket]} requests a minute, {waiting:.0f}s to wait",
            )
        self._taken.setdefault(bucket, deque()).append(self._clock())


# -- reading what the service answered --------------------------------------


def _number(value: Any) -> float | None:
    """A figure, or nothing.

    A string that happens to hold a number counts; anything else does not.
    """
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int | float):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value.strip())
        except ValueError:
            return None
    else:
        return None
    if number != number or number in (float("inf"), float("-inf")):  # NaN or infinity
        return None
    return number


def _plausible(column: str, value: float) -> bool:
    """Whether *value* could be a real per-100 g figure for *column*."""
    if value < 0.0:
        return False
    ceiling = MAX_KCAL_100G if column == "kcal_100g" else MAX_GRAMS_100G
    return value <= ceiling


def figures_from(nutriments: Mapping[str, Any]) -> dict[str, float | None]:
    """The per-100 g figures of one product, or raise when they cannot be stored.

    **Energy is read from ``energy-kcal_100g`` and from nothing else.** The service also serves
    ``energy_100g``, which is kilojoules: measured on one product, ``energy-kcal_100g`` was 539
    while ``energy_100g`` and ``energy-kj_100g`` were both 2252. Reading the wrong one would
    overstate every meal by about 4.18 times, and it would look like a plausible number.

    All four required figures must be there. ``food_item`` stores the three macronutrients as
    ``NOT NULL DEFAULT 0``, so a missing one would be recorded as zero grams -- a figure nobody
    measured, which is exactly what this application must never do.
    """
    figures: dict[str, float | None] = {}
    missing: list[str] = []
    for column, nutrient in REQUIRED_NUTRIENTS.items():
        value = _number(nutriments.get(f"{nutrient}_100g"))
        if value is None:
            missing.append(nutrient)
        elif not _plausible(column, value):
            raise OffError(
                "off_product_incomplete",
                f"{nutrient} per 100 g is {value}, which cannot be true",
            )
        else:
            figures[column] = value
    if missing:
        raise OffError("off_product_incomplete", f"no figure for {', '.join(sorted(missing))}")
    for column, nutrient in OPTIONAL_NUTRIENTS.items():
        value = _number(nutriments.get(f"{nutrient}_100g"))
        figures[column] = value if value is not None and _plausible(column, value) else None
    return figures


def _brand(value: Any) -> str | None:
    """The brand, from either shape the two services use.

    The product API answers a comma-joined string (``"Ferrero, Nutella"``) and the search service
    answers a list with a language prefix on each entry (``["xx:Młyn Kopytowa"]``). One field
    name, two types, so both are handled here and nowhere else.
    """
    if isinstance(value, str):
        text = value.strip()
        return text or None
    if isinstance(value, list):
        names = [
            part.split(":", 1)[-1].strip()
            for part in value
            if isinstance(part, str) and part.strip()
        ]
        return ", ".join(name for name in names if name) or None
    return None


def _name(product: Mapping[str, Any], language: str) -> str:
    """The product's name in the interface's language where it has one, else its plain name."""
    for key in (f"product_name_{language.lower()}", "product_name"):
        value = product.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    raise OffError("off_product_has_no_name", f"{product.get('code')} has no name")


def product_from(product: Mapping[str, Any], *, language: str) -> dict[str, Any]:
    """One answered product as the columns of ``food_item``, or raise saying why it cannot be."""
    nutriments = product.get("nutriments")
    if not isinstance(nutriments, Mapping):
        raise OffError("off_product_incomplete", "the product carries no nutriments at all")
    row: dict[str, Any] = {
        "ean": str(product.get("code") or "").strip() or None,
        "name": _name(product, language),
        "brand": _brand(product.get("brands")),
        **figures_from(nutriments),
    }
    serving = _number(product.get("serving_quantity"))
    row["serving_g"] = serving if serving is not None and 0.0 < serving <= 5000.0 else None
    return row


# -- asking the service -----------------------------------------------------


def _get(client: HttpClient, url: str, params: Mapping[str, Any], *, what: str) -> Any:
    """One request, with every way it can fail turned into a code.

    A body that is not JSON is ``off_unreachable`` and never "not found": when the legacy search
    endpoint was measured it answered 503 with an HTML page, and reading that as an empty result
    would have told the user their product does not exist.
    """
    try:
        response = client.get(url, params=dict(params))
    except OfflineModeError as exc:
        raise OffError("off_is_offline", str(exc)) from exc
    except httpx.HTTPError as exc:
        raise OffError("off_unreachable", f"{what}: {exc}") from exc
    try:
        payload = response.json()
    except ValueError as exc:
        raise OffError(
            "off_unreachable", f"{what}: answered {response.status_code}, and not with JSON"
        ) from exc
    if not isinstance(payload, dict):
        raise OffError("off_unreachable", f"{what}: answered JSON that is not an object")
    if response.status_code == 429:
        raise OffError("off_rate_limited", f"{what}: the service asked us to slow down")
    return payload


def fetch_product(
    client: HttpClient,
    code: str,
    *,
    limiter: RateLimiter,
    language: str = "en",
) -> dict[str, Any]:
    """Ask the service for one barcode and return it as the columns of ``food_item``.

    Not found is decided by the body, never by the status code. Measured: a barcode that exists
    answers 200 with ``result.id = "product_found"``; one that does not answers **404** with
    ``result.id = "product_not_found"``, although the documentation says 200. A status code is
    therefore a hint and the body is the answer.
    """
    barcode = code.strip()
    if not barcode:
        raise OffError("off_product_not_found", "no barcode given")
    limiter.take("product")
    fields = PRODUCT_FIELDS
    if language.lower() != "en":
        fields = f"{fields},product_name_{language.lower()}"
    payload = _get(
        client,
        f"{PRODUCT_BASE}/{barcode}.json",
        {"fields": fields},
        what=f"barcode {barcode}",
    )
    result = payload.get("result")
    outcome = result.get("id") if isinstance(result, Mapping) else None
    product = payload.get("product")
    if outcome == "product_found" and isinstance(product, Mapping):
        row = product_from(product, language=language)
        # The service normalises a barcode: asked for `0000000000017` it answered `00000017`.
        # What was asked for is what gets stored, so looking the same code up twice finds the
        # cached row instead of asking again.
        row["ean"] = barcode
        return row
    if outcome == "product_not_found" or payload.get("status") in ("failure", 0):
        raise OffError("off_product_not_found", f"{barcode} is not in Open Food Facts")
    raise OffError("off_unreachable", f"barcode {barcode}: the answer said {outcome!r}")


def search_products(
    client: HttpClient,
    text: str,
    *,
    limiter: RateLimiter,
    limit: int = SEARCH_LIMIT,
    language: str = "en",
) -> list[dict[str, Any]]:
    """Candidates for a name, never products: nothing here is stored.

    Two reasons it is only a candidate list. The search index answers 32-bit figures -- 6.8 g of
    fat comes back as ``6.80000019073486`` -- so storing them would record a rounding artefact as
    the manufacturer's figure. And a hit may carry no nutriments at all, which is only knowable
    per hit. Confirming a candidate fetches it by barcode, which is one more request on an action
    the user took deliberately.
    """
    query = text.strip()
    if not query:
        return []
    limiter.take("search")
    payload = _get(
        client,
        SEARCH_URL,
        {
            "q": query,
            "page_size": max(1, min(int(limit), SEARCH_LIMIT)),
            "fields": "code,product_name,brands,quantity,nutriments",
        },
        what=f"search for {query!r}",
    )
    hits = payload.get("hits")
    if not isinstance(hits, list):
        raise OffError("off_unreachable", "the search answered no list of hits")
    candidates: list[dict[str, Any]] = []
    for hit in hits:
        if not isinstance(hit, Mapping):
            continue
        barcode = str(hit.get("code") or "").strip()
        if not barcode:
            continue
        try:
            name = _name(hit, language)
        except OffError:
            continue  # a nameless hit cannot be told from another nameless hit
        nutriments = hit.get("nutriments")
        kcal = (
            _number(nutriments.get("energy-kcal_100g")) if isinstance(nutriments, Mapping) else None
        )
        complete = False
        if isinstance(nutriments, Mapping):
            try:
                figures_from(nutriments)
            except OffError:
                complete = False
            else:
                complete = True
        candidates.append(
            {
                "ean": barcode,
                "name": name,
                "brand": _brand(hit.get("brands")),
                "quantity": (str(hit.get("quantity")).strip() or None)
                if hit.get("quantity")
                else None,
                "kcal_100g": kcal if kcal is not None and _plausible("kcal_100g", kcal) else None,
                "complete": complete,
            }
        )
    return candidates


# -- storing it -------------------------------------------------------------


def _store(database: Database, row: Mapping[str, Any], *, now: dt.datetime) -> dict[str, Any]:
    """Write one fetched product and return it as the diary reads products."""
    columns = [
        "ean",
        "name",
        "brand",
        "kcal_100g",
        "protein_100g",
        "carbs_100g",
        "fat_100g",
        "sugars_100g",
        "saturated_fat_100g",
        "fiber_100g",
        "salt_100g",
        "serving_g",
    ]
    with database.transaction() as cursor:
        cursor.execute(
            f"INSERT INTO food_item ({', '.join(columns)}, source, off_updated_at) "  # noqa: S608
            f"VALUES ({', '.join('?' for _ in columns)}, 'off', ?)",
            [row.get(column) for column in columns] + [now],
        )
        return _last(
            cursor,
            f"SELECT {FOOD_COLUMNS} FROM food_item WHERE ean = ?",  # noqa: S608
            [row["ean"]],
        )


Origin = Literal["database", "catalogue", "service"]


def lookup_ean(
    database: Database,
    client: HttpClient | None,
    code: str,
    *,
    limiter: RateLimiter | None,
    language: str = "en",
    now: dt.datetime | None = None,
) -> tuple[dict[str, Any], Origin]:
    """One product by barcode, and where it came from.

    Asked in this order, and the order is the point: the user's own products, then the imported
    catalogue, then the service. The first two send nothing anywhere, so the answer says which of
    the three it was -- this is the one feature that can send anything out of the house, and
    whether it did is a fact the person is entitled to see.

    Pass ``client=None`` for offline mode. The catalogue still answers, because it is a file on
    this computer; only the last step is refused, with ``off_is_offline``.

    **A product this database already holds is never refreshed.** Recipes recompute their
    figures from ``food_item`` every time they are read, so quietly rewriting a product would
    quietly rewrite the energy of every recipe it appears in, and a product the user corrected
    themselves would lose their correction. Their row wins, whatever the catalogue or the service
    now says. A product found in the catalogue is copied into ``food_item`` under the barcode as
    asked for, exactly as a fetched one is.
    """
    # Imported here: off_import reads this module's limits, so a module-level import would be a
    # cycle.
    from .off_import import catalogue_product

    barcode = code.strip()
    if not barcode:
        raise OffError("off_product_not_found", "no barcode given")
    cached = food_by_ean(database, barcode)
    if cached is not None:
        return cached, "database"
    when = now or dt.datetime.now(dt.UTC)
    listed = catalogue_product(database, barcode)
    if listed is not None:
        row = {
            "ean": barcode,
            **{key: listed[key] for key in ("name", "brand", *REQUIRED_NUTRIENTS)},
            **{key: listed[key] for key in OPTIONAL_NUTRIENTS},
            "serving_g": None,
        }
        stored = _store(database, row, now=when)
        logger.info("stored %s from the Open Food Facts catalogue", barcode)
        return stored, "catalogue"
    if client is None or limiter is None:
        raise OffError("off_is_offline", f"{barcode} is not in the catalogue, and this is offline")
    row = fetch_product(client, barcode, limiter=limiter, language=language)
    stored = _store(database, row, now=when)
    logger.info("stored %s from Open Food Facts", barcode)
    return stored, "service"
