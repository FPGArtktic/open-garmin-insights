"""Robot keyword library for Open Food Facts: barcode lookup and search by name.

Nothing here asserts. Every keyword returns plain data or raises the application's own
``OffError``, and the ``.robot`` suite decides what that means.

**No request ever leaves the machine.** The real :class:`HttpClient` is used, with its offline
guard and its User-Agent, over an ``httpx.MockTransport``: the seam is the transport and nothing
above it is stubbed, so a test still proves that the guard runs and that the header is sent.

The fixtures are **synthetic products in the envelope shape measured against the live service on
2026-12-22**, built here rather than committed: the shape is what the code depends on, and
committing somebody else's product data would import a licence question for nothing. What was
measured is recorded in ``docs/adr/0017-open-food-facts.md``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import httpx
from fastapi.testclient import TestClient

from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise
from open_garmin_insights.http import HttpClient
from open_garmin_insights.nutrition import off_client

BASE_URL = "http://127.0.0.1"

#: The HTML the legacy search endpoint actually answered when it was measured: a 503 with a page
#: about needing an account. A client that reads a body like this as "no results" would tell the
#: user their product does not exist.
ACCOUNT_WALL_HTML = (
    "<!doctype html><html><head><title>Page accessible to users with an Open Food Facts "
    "account</title></head><body><p>Please log in.</p></body></html>"
)


class FakeClock:
    """A clock the suite moves by hand, so a rate limit can be proved without waiting a minute."""

    def __init__(self) -> None:
        self.now = 1_000.0

    def __call__(self) -> float:
        return self.now


class OgiOff:
    """Serves scripted Open Food Facts answers, and runs the real client against them."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._client: TestClient | None = None
        self._http: HttpClient | None = None
        self._clock = FakeClock()
        self._limiter = off_client.RateLimiter(clock=self._clock)
        self._products: dict[str, dict[str, Any]] = {}
        self._hits: list[dict[str, Any]] = []
        self._requests: list[httpx.Request] = []
        self._fault: str = ""

    # -- lifecycle -----------------------------------------------------

    def open_a_database_with_no_food(self, language: str = "en") -> None:
        self.close_everything()
        self._database = initialise(None, language)

    def close_everything(self) -> None:
        if self._client is not None:
            self._client.__exit__(None, None, None)
            self._client = None
        if self._http is not None:
            self._http.close()
            self._http = None
        if self._database is not None:
            self._database.close()
            self._database = None

    def _database_or_open(self) -> Database:
        if self._database is None:
            self.open_a_database_with_no_food()
        assert self._database is not None
        return self._database

    # -- what this database already holds -------------------------------

    def add_a_product(self, name: str, **fields: Any) -> dict[str, Any]:
        """The user's own product, written straight into this suite's database.

        Its own keyword rather than `OgiNutrition`'s, because that library opens a database of
        its own and a product seeded there would not be the one a lookup here reads.
        """
        from open_garmin_insights.nutrition import create_food

        figures = {key: float(value) for key, value in fields.items() if key != "ean"}
        return create_food(self._database_or_open(), name=name, ean=fields.get("ean"), **figures)

    def a_product_in_the_catalogue(self, code: str, name: str, **figures: Any) -> None:
        """One row of the imported Open Food Facts catalogue, written straight into the table.

        ``code`` is kept as given, the barcode column as its canonical form, exactly as the
        importer writes them. Figures default to a plausible complete product.
        """
        from open_garmin_insights.nutrition.barcode import canonical_barcode

        values = {"kcal": 370.0, "protein": 13.0, "carbs": 60.0, "fat": 7.0}
        values.update({key: float(value) for key, value in figures.items()})
        self._database_or_open().execute(
            "INSERT INTO off_product (barcode, code, name, kcal_100g, protein_100g, carbs_100g, "
            "fat_100g, imported_at) VALUES (?, ?, ?, ?, ?, ?, ?, now())",
            [
                canonical_barcode(code),
                code,
                name,
                values["kcal"],
                values["protein"],
                values["carbs"],
                values["fat"],
            ],
        )

    def every_product(self) -> list[dict[str, Any]]:
        """Every row of ``food_item``, so a test can prove that nothing was stored."""
        return self._database_or_open().query_dicts(
            "SELECT food_item_id, ean, name, source FROM food_item ORDER BY food_item_id"
        )

    @staticmethod
    def off_codes() -> list[str]:
        """Every code the module declares it can fail with."""
        return sorted(off_client.OFF_CODES)

    @staticmethod
    def off_codes_in_the_source() -> list[str]:
        """Every code the module and its router actually raise, read from their source.

        Both halves are needed: a code declared and never raised is dead, and a code raised and
        never declared reaches the user as a bare identifier, because the sentence-parity test
        reads the declaration rather than the code.
        """
        root = Path(__file__).resolve().parents[2] / "src" / "open_garmin_insights"
        codes: set[str] = set()
        for source in (root / "nutrition" / "off_client.py", root / "api" / "nutrition.py"):
            text = source.read_text(encoding="utf-8")
            codes |= set(re.findall(r'OffError\(\s*\n?\s*"(off_[a-z_]+)"', text))
            codes |= set(re.findall(r'"(off_[a-z_]+)":\s*\d', text))
            codes |= set(re.findall(r'detail="(off_[a-z_]+)"', text))
        return sorted(codes)

    # -- the service, as this suite pretends it is ----------------------

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self._requests.append(request)
        if self._fault == "refused":
            raise httpx.ConnectError("connection refused", request=request)
        if self._fault == "timeout":
            raise httpx.ReadTimeout("took too long", request=request)
        if self._fault == "account_wall":
            return httpx.Response(
                503, text=ACCOUNT_WALL_HTML, headers={"content-type": "text/html"}, request=request
            )
        if self._fault == "too_many":
            return httpx.Response(429, json={"status": "failure"}, request=request)
        path = request.url.path
        if path.startswith("/api/v3/product/"):
            code = path.removeprefix("/api/v3/product/").removesuffix(".json")
            return self._product_answer(code, request)
        if path == "/search":
            size = int(request.url.params.get("page_size", "20"))
            return httpx.Response(
                200,
                json={"hits": self._hits[:size], "count": len(self._hits), "page": 1},
                request=request,
            )
        return httpx.Response(404, json={"status": "failure"}, request=request)  # pragma: no cover

    def _product_answer(self, code: str, request: httpx.Request) -> httpx.Response:
        product = self._products.get(code)
        if product is None:
            # Measured: an absent barcode answers 404 with this body, although the documentation
            # says 200. The status is a hint; `result.id` is the answer.
            return httpx.Response(
                404,
                json={
                    "code": code,
                    "errors": [{"message": {"id": "product_not_found"}}],
                    "result": {"id": "product_not_found", "name": "Product not found"},
                    "status": "failure",
                    "warnings": [],
                },
                request=request,
            )
        return httpx.Response(
            200,
            json={
                "code": code,
                "errors": [],
                "product": product,
                "result": {"id": "product_found", "name": "Product found"},
                "status": "success",
                "warnings": [],
            },
            request=request,
        )

    def _transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._answer)

    def a_client(self, offline: bool = False) -> None:
        """The real client over the scripted transport, so the guard and the header are real."""
        if self._http is not None:
            self._http.close()
        self._http = HttpClient(offline=offline, transport=self._transport())

    def _http_or_open(self) -> HttpClient:
        if self._http is None:
            self.a_client()
        assert self._http is not None
        return self._http

    # -- what the service holds -----------------------------------------

    @staticmethod
    def _nutriments(
        kcal: Any = None,
        protein: Any = None,
        carbs: Any = None,
        fat: Any = None,
        **extra: Any,
    ) -> dict[str, Any]:
        """Only the keys that were given, as the service answers only the fields it has.

        ``energy_100g`` and ``energy-kj_100g`` are written alongside the kcal figure whenever one
        is given, because that is what the service does -- and reading the wrong one is the one
        mistake here that would produce a plausible, badly wrong number.
        """
        out: dict[str, Any] = {}
        if kcal is not None:
            out["energy-kcal_100g"] = float(kcal)
            out["energy-kcal_unit"] = "kcal"
            out["energy_100g"] = round(float(kcal) * 4.184, 1)
            out["energy-kj_100g"] = round(float(kcal) * 4.184, 1)
        for key, value in (
            ("proteins_100g", protein),
            ("carbohydrates_100g", carbs),
            ("fat_100g", fat),
        ):
            if value is not None:
                out[key] = float(value)
        # Spelled out rather than derived: the service writes `saturated-fat_100g` with a
        # hyphen and `saturated_fat_100g` is this application's own column name, so a rule that
        # turned one into the other by string surgery would be a guess.
        optional = {
            "sugars": "sugars_100g",
            "saturated_fat": "saturated-fat_100g",
            "fiber": "fiber_100g",
            "salt": "salt_100g",
        }
        for key, value in extra.items():
            if value is None:
                continue
            out[optional.get(key, key)] = float(value)
        return out

    def a_product_in_the_service(
        self,
        ean: str,
        name: str,
        kcal: Any = None,
        protein: Any = None,
        carbs: Any = None,
        fat: Any = None,
        brand: Any = None,
        quantity: Any = None,
        serving: Any = None,
        **extra: Any,
    ) -> None:
        """One synthetic product the scripted service will answer for *ean*."""
        product: dict[str, Any] = {
            "code": ean,
            "nutriments": self._nutriments(kcal, protein, carbs, fat, **extra),
        }
        if name:
            product["product_name"] = name
        if brand is not None:
            product["brands"] = brand
        if quantity is not None:
            product["quantity"] = quantity
        if serving is not None:
            product["serving_quantity"] = serving
        self._products[ean] = product

    def a_product_named_only_in(self, ean: str, language: str, name: str, **figures: Any) -> None:
        """A product whose name exists only under a language suffix."""
        self.a_product_in_the_service(ean, "", **figures)
        self._products[ean][f"product_name_{language}"] = name

    def the_product_also_carries(self, ean: str, key: str, value: Any) -> None:
        """Put one raw field on a registered product, to test a shape rather than a figure."""
        self._products[ean][key] = value

    def a_search_hit(
        self,
        ean: str,
        name: str,
        kcal: Any = None,
        protein: Any = None,
        carbs: Any = None,
        fat: Any = None,
        brand: Any = None,
        quantity: Any = None,
    ) -> None:
        """One hit the scripted search service will answer, in the shape it really answers.

        ``brands`` is a **list with a language prefix** here, which is not the shape the product
        endpoint uses for the same field name.
        """
        hit: dict[str, Any] = {"code": ean, "_score": 20.0}
        if name:
            hit["product_name"] = name
        figures = self._nutriments(kcal, protein, carbs, fat)
        if figures:
            hit["nutriments"] = figures
        if brand is not None:
            hit["brands"] = [f"xx:{brand}"]
        if quantity is not None:
            hit["quantity"] = quantity
        self._hits.append(hit)

    def the_service_is(self, fault: str) -> None:
        """Make every request fail one way.

        One of ``refused``, ``timeout``, ``account_wall`` or ``too_many``.
        """
        self._fault = "" if fault.lower() in ("well", "fine", "") else fault.lower()

    # -- calling it -----------------------------------------------------

    def look_up(self, ean: str, language: str = "en") -> dict[str, Any]:
        """One barcode through the real client. Returns the product and where it came from.

        ``from_cache`` is true when nothing was sent, which is what it has always meant; ``origin``
        says which of the database and the catalogue answered instead.
        """
        product, origin = off_client.lookup_ean(
            self._database_or_open(),
            self._http_or_open(),
            ean,
            limiter=self._limiter,
            language=language,
        )
        return {"product": product, "from_cache": origin != "service", "origin": origin}

    def look_up_offline(self, ean: str, language: str = "en") -> dict[str, Any]:
        """One barcode with no client at all, as offline mode asks. Returns as :meth:`look_up`."""
        product, origin = off_client.lookup_ean(
            self._database_or_open(), None, ean, limiter=None, language=language
        )
        return {"product": product, "from_cache": origin != "service", "origin": origin}

    def looking_up_offline_fails_with(self, ean: str) -> str:
        """The code an offline lookup refuses with, or ``none``."""
        try:
            self.look_up_offline(ean)
        except off_client.OffError as error:
            return error.code
        return "none"

    def search_for(
        self, text: str, limit: Any = None, language: str = "en"
    ) -> list[dict[str, Any]]:
        kwargs: dict[str, Any] = {"limiter": self._limiter, "language": language}
        if limit is not None:
            kwargs["limit"] = int(limit)
        return off_client.search_products(self._http_or_open(), text, **kwargs)

    def figures_of(self, nutriments: dict[str, Any]) -> dict[str, Any]:
        """The figure reader on its own, for the cases that are about arithmetic only."""
        return off_client.figures_from(nutriments)

    def read_the_product(self, product: dict[str, Any], language: str = "en") -> dict[str, Any]:
        return off_client.product_from(product, language=language)

    # -- what happened ---------------------------------------------------

    def requests_made(self) -> list[str]:
        return [str(request.url) for request in self._requests]

    def how_many_requests(self) -> int:
        return len(self._requests)

    def forget_the_requests(self) -> None:
        self._requests.clear()

    def the_user_agent_sent(self) -> str:
        if not self._requests:
            return ""
        return self._requests[-1].headers.get("user-agent", "")

    def the_fields_asked_for(self) -> str:
        if not self._requests:
            return ""
        return self._requests[-1].url.params.get("fields", "")

    def advance_the_clock(self, seconds: Any) -> None:
        self._clock.now += float(seconds)

    def seconds_to_wait_for(self, bucket: str) -> float:
        return self._limiter.wait_s(bucket)

    def slots_used(self, bucket: str) -> int:
        """How much of *bucket*'s allowance has been spent.

        Asked for directly because the seconds-to-wait figure is zero both when nothing was spent
        and when one request of fifteen was, so it cannot tell "refused before the limiter" from
        "counted, then refused".
        """
        return len(self._limiter._taken.get(bucket, ()))

    def take_a_slot(self, bucket: str, times: Any = 1) -> None:
        """Spend *times* requests of *bucket*'s allowance without making any."""
        for _ in range(int(times)):
            self._limiter.take(bucket)

    # -- over HTTP --------------------------------------------------------

    def open_an_application(self, offline: bool = False, language: str = "en") -> None:
        """The real application, with the scripted transport in place of the outbound client."""
        database = self._database_or_open()
        app = create_app(database, Settings(language=language, offline=offline))
        app.state.http_client = HttpClient(offline=offline, transport=self._transport())
        app.state.off_limiter = self._limiter
        client = TestClient(app, base_url=BASE_URL)
        client.__enter__()
        self._client = client

    def post_json(
        self, path: str, body: dict[str, Any], headers: dict[str, str] | None = None
    ) -> dict[str, Any]:
        assert self._client is not None, "open an application first"
        response = self._client.post(path, json=body, headers=headers or {})
        try:
            payload = response.json()
        except ValueError:  # pragma: no cover - the API always answers JSON
            payload = {}
        return {"status": response.status_code, "body": payload}
