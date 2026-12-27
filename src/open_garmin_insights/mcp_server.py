"""The MCP server mounted at ``/mcp`` in the same process as the web UI.

Thin by design: a tool is a short wrapper over the same business-logic function the HTTP API
calls, so the UI and any MCP client always report the same numbers.

External clients (Claude Desktop, OpenCode) never see the built-in assistant's system prompt, so
the rules that matter are carried by ``instructions`` below and enforced in each tool's contract.

Describes: this module. See ``docs/dev/mcp-tools.md``.
"""

from __future__ import annotations

import datetime as dt
import inspect
import logging
from collections.abc import Callable
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from . import APP_NAME, __version__
from .analytics import (
    RECOVERY_METRICS,
    WeightError,
    classify,
    daily_balance,
    local_today,
    log_weight,
    progress,
    recovery_trend,
    selection,
    sets_and_lengths,
    training,
    weight_trend,
)
from .analytics.trend import MAXIMUM_WINDOW_DAYS
from .config import Settings
from .db import Database
from .nutrition import diary, off_client, off_import
from .plain import plain
from .query import MAX_ROWS, MAX_SQL_CHARS, QueryError, run_query

logger = logging.getLogger(__name__)

#: Short version of the assistant rules, sent to every MCP client on connect.
INSTRUCTIONS = """\
These tools read and write one person's own training and nutrition database.

Rules that the tool contracts also enforce:

- Never state energy or macronutrients that did not come from a tool result.
- The same holds for every training figure. Describe a session in words if that helps, but do not
  work out a pace, an average, a trend or a session's type yourself: those come from a tool, which
  computes them from the stored records and knows the athlete's own thresholds. A figure you
  calculated looks exactly like a measured one to the person reading it.
- `log_food` takes a food_item_id or a recipe_id plus grams. It has no kcal or macro arguments:
  the server computes them from the stored product.
- When no stored product matches, offer the candidates `search_food` found or ask the person what
  they ate. Do not estimate unless the person asked for an estimate or agreed to one.
- A value you estimated yourself may only be written with `log_food_estimate`, which requires a
  short written basis. Such an entry is stored as estimated and stays unconfirmed until the person
  accepts or corrects it in the app.
- A meal_slot_id comes from `nutrition_day`; never guess one.
- Say that something was logged only after the tool that writes it has answered. When the person
  asks you to log something, call the tool in that same turn instead of saying that you will.
- Day totals report confirmed and estimated energy separately. Keep them separate when you report.
- Say when data is missing or a sample is too small, and name the date range and metric you used.
- Never propose an energy target below the one stored in `nutrition_target`, unless the person has
  asked to change the targets themselves. Arithmetic from a weight goal is not a reason to suggest
  eating less than the person has already decided on.
- No medical diagnosis. For pain, injury or an abnormal reading, recommend seeing a physician.
"""


#: Reads only, and only what is stored.
READ = ToolAnnotations(read_only_hint=True, destructive_hint=False, open_world_hint=False)
#: Adds a row the person can see and remove on the Nutrition or Body weight screen.
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)
#: A barcode lookup stores the product it finds as the person's own, and online it may ask
#: Open Food Facts: a write, and one that reaches outside the computer. Asking twice stores once.
LOOKUP = ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=True
)

#: The tools this server offers, in the order a reader meets them. A test holds the live list to
#: this one, so a tool added or dropped is a decision rather than an accident.
TOOL_NAMES: tuple[str, ...] = (
    "list_activities",
    "activity_detail",
    "activity_range",
    "strength_sets",
    "pool_lengths",
    "session_types",
    "progress_trend",
    "weekly_load",
    "recovery_trend",
    "weight_trend",
    "daily_balance",
    "nutrition_day",
    "search_food",
    "lookup_ean",
    "log_food",
    "log_food_estimate",
    "log_weight",
    "log_water",
    "query_sql",
)

Day = Annotated[dt.date, Field(description="A calendar day, YYYY-MM-DD.")]


def create_mcp_server(database: Database, state: Callable[[], Any]) -> MCPServer:
    """Build the MCP server and its tools.

    *state* returns the application's live ``app.state``, read at every call: the settings are
    replaced whenever the person changes one, so a server that kept the object it was built with
    would go on answering online after offline mode was switched on.
    """
    server: MCPServer = MCPServer(
        name=APP_NAME,
        title="Open Garmin Insights",
        version=__version__,
        instructions=INSTRUCTIONS,
        website_url=f"https://github.com/FPGArtktic/{APP_NAME}",
    )
    # Kept on the server so the built-in assistant reaches the same objects without a global.
    # The names are prefixed on purpose: MCPServer already owns `settings`, and overwriting it
    # breaks streamable_http_app(), which reads `self.settings.auth`.
    server.ogi_database = database  # type: ignore[attr-defined]
    server.ogi_state = state  # type: ignore[attr-defined]

    def settings() -> Settings:
        return state().settings

    def tool(**options: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """``server.tool`` with the docstring dedented, as Python 3.13 does and 3.12 does not.

        The SDK takes ``__doc__`` as it is, so on 3.12 every description reached external
        clients, the built-in assistant and ``docs/dev/mcp-tools.md`` with the source's
        indentation in it, and the contract differed with the interpreter.
        """

        def register(fn: Callable[..., Any]) -> Callable[..., Any]:
            return server.tool(description=inspect.cleandoc(fn.__doc__ or ""), **options)(fn)

        return register

    # A tool whose plain name is also the name of the function it wraps is defined under another
    # name and registered with `name=`: inside this function the definition would otherwise
    # shadow the import, and the tool would call itself.

    def today() -> dt.date:
        return local_today(settings().timezone)

    # -- activities ----------------------------------------------------------------------------

    @tool(annotations=READ, structured_output=True)
    def list_activities(
        limit: Annotated[int, Field(ge=1, le=training.MAXIMUM_PAGE)] = 20,
        offset: Annotated[int, Field(ge=0)] = 0,
        sport: Annotated[
            str | None, Field(description="A FIT sport name, such as running or cycling.")
        ] = None,
        since: Day | None = None,
        until: Day | None = None,
    ) -> dict[str, Any]:
        """List recorded activities, newest first, one page at a time.

        Each item is a summary: sport, start time, local date, duration_s, moving_duration_s,
        distance_m, elevation_gain_m, average and maximum heart rate (bpm) and speed (m/s), and
        kcal as the watch recorded it, and `session_type` for a run, ride or paddle (see
        `session_types` for why). `total` is how many match. Positions are never included.
        """
        return plain(
            training.list_activities(
                database, limit=limit, offset=offset, sport=sport, since=since, until=until
            )
        )

    @tool(annotations=READ, structured_output=True)
    def activity_detail(activity_id: str) -> dict[str, Any]:
        """One activity: its summary, its laps and its time in each heart-rate zone.

        The zones carry the athlete's own boundaries from the file (lower_bpm, upper_bpm).
        `has_route` says whether positions were recorded; the positions themselves are never
        returned. `strength` and `pool` are what `strength_sets` and `pool_lengths` return, when
        the file carried sets or lengths, and null otherwise.
        """
        detail = training.activity_detail(database, activity_id)
        if detail is None:
            raise ToolError("unknown_activity")
        return plain(detail)

    @tool(name="activity_range", annotations=READ, structured_output=True)
    def activity_range_tool(
        activity_id: str,
        start_s: Annotated[
            float,
            Field(ge=0, le=selection.MAX_RANGE_S, description="Seconds from the activity's start."),
        ],
        end_s: Annotated[
            float,
            Field(ge=0, le=selection.MAX_RANGE_S, description="Seconds from the activity's start."),
        ],
    ) -> dict[str, Any]:
        """What one stretch of an activity was, between two moments counted from its start.

        The same figures the app shows for a stretch selected on its charts, computed over every
        stored record in the stretch. Use this, not query_sql, for any average over part of an
        activity: the watch records at uneven intervals, so a plain mean of the samples is wrong.
        avg_hr_bpm, avg_cadence_rpm, avg_power_w and avg_temperature_c are time-weighted over
        moving time; avg_speed_mps is the moving distance over the moving time. The temperature
        is the watch's own sensor, warmed by the wrist: never report it as the air's. A gap longer
        than the moving threshold, a stopped watch, is left out of both. Altitude has no mean:
        start_altitude_m, end_altitude_m, elevation_gain_m and elevation_loss_m. The stretch
        snaps to the records inside it, so start_s and end_s are the ones used, and
        record_count says how many records it holds; with fewer than two every figure is null,
        which means the stretch is too short, not that nothing happened. hr_zones is the time
        in each of the athlete's own zones; lap_indexes are the laps it shares time with.
        """
        answer = selection.summarise(database, activity_id, start_s, end_s)
        if answer is None:
            raise ToolError("unknown_activity")
        return plain(answer)

    @tool(name="strength_sets", annotations=READ, structured_output=True)
    def strength_sets_tool(activity_id: str) -> dict[str, Any]:
        """A strength session's sets, as the watch recorded them, and what the athlete added.

        Per set: set_type (active or rest), duration_s, repetitions, and `flags` naming any
        figure that cannot be real (`reps_too_fast`, `reps_too_slow`, `set_too_long`,
        `rest_too_long`, each with the value and the limit). The watch cannot say which exercise
        it was: `watch_suggestion` is its guess and must be called a guess; `exercise_label` is
        the athlete's own name for it. A load is known only where `effective_load_kg` is set, and
        `load_source` says whether the athlete typed it or the file held it. The summary counts
        sets the athlete has not excluded; `volume_kg` is null when no set carries a load, and
        that means no load was recorded, not that nothing was lifted. Never infer a load.
        """
        answer = sets_and_lengths.strength_sets(database, activity_id)
        if answer is None:
            raise ToolError("unknown_activity")
        return plain(answer)

    @tool(name="pool_lengths", annotations=READ, structured_output=True)
    def pool_lengths_tool(activity_id: str) -> dict[str, Any]:
        """A pool swim's lengths, as the watch detected them, with a summary and each stroke's.

        Per length: length_type (active, or idle, which is rest), duration_s, strokes,
        swim_stroke, swolf (seconds plus strokes) and speed_mps (pool length over seconds).
        A length is the watch detecting a turn, not a measured distance, so distance_m is the
        count of active lengths times pool_length_m and must be described as that. `flags` mark
        a length whose strokes are far from the session's typical length of the same stroke, a
        likely missed or phantom turn. Compare SWOLF and pace only within one pool length and
        one stroke. Swimmers read pace per 100 m (or per 100 yd).
        """
        answer = sets_and_lengths.pool_lengths(database, activity_id)
        if answer is None:
            raise ToolError("unknown_activity")
        return plain(answer)

    @tool(name="session_types", annotations=READ, structured_output=True)
    def session_types_tool(
        limit: Annotated[int, Field(ge=1, le=classify.MAXIMUM_PAGE)] = 50,
        offset: Annotated[int, Field(ge=0)] = 0,
        sport: Annotated[
            str | None,
            Field(description="running, cycling, kayaking, paddling or stand_up_paddleboarding."),
        ] = None,
        since: Day | None = None,
        until: Day | None = None,
        session_type: Annotated[
            str | None,
            Field(
                description="Only sessions of this type: recovery, easy, long, tempo, threshold, "
                "intervals, sprint, race or unclassified."
            ),
        ] = None,
    ) -> dict[str, Any]:
        """What kind of session each run, ride and paddle was, and why, newest first.

        The type was decided by fixed rules from the recorded samples, against the athlete's own
        earlier sessions of the same sport over the previous `window_days` days -- never from the
        activity's name, and never by a model. `session_type` is the type that counts: the
        athlete's own when they set one (`override_type`), else the rules' (`rules_type`).
        `rule` names the rule that fired, `features` the figures it read and `thresholds` the
        athlete's own levels it compared them with, all with units in the keys (speeds in m/s,
        heart rates in bpm). `unclassified` is a real answer: with `rule` `no_history` there were
        fewer than `min_sessions` earlier sessions to compare with. A race is only ever set by
        the athlete. `counts` divides every session matching the other filters by type.

        Compare sessions only within one type: an easy run and an interval session differ by
        design, not by form. You cannot change a type; the athlete can, in the app.
        """
        try:
            return plain(
                classify.session_types(
                    database,
                    sport=sport,
                    since=since,
                    until=until,
                    session_type=session_type,
                    limit=limit,
                    offset=offset,
                )
            )
        except classify.ClassifyError as error:
            raise ToolError(error.code) from None

    @tool(name="progress_trend", annotations=READ, structured_output=True)
    def progress_trend_tool(
        sport: Annotated[
            str,
            Field(description="running, cycling, kayaking, paddling or stand_up_paddleboarding."),
        ],
        session_type: Annotated[
            str,
            Field(description="recovery, easy, long, tempo, threshold, intervals, sprint or race."),
        ],
        metric: Annotated[
            str | None,
            Field(
                description="efficiency or decoupling (recovery, easy, long); block_efficiency "
                "(tempo, threshold); work_rate or hr_recovery (intervals, sprint); race_time "
                "(race). Left out, the type's first."
            ),
        ] = None,
        since: Day | None = None,
        until: Day | None = None,
    ) -> dict[str, Any]:
        """Progress inside one sport and one session type, as the app's progress view shows it.

        Sessions of different types are never compared: an easy run and an interval session
        differ by design. `series` splits the type further into sessions comparable with each
        other; `held_constant` says what a series' sessions share (speed or power, indoors or
        out, rep length `rep_m`/`rep_s`, race `distance_m`), and `unit` names the unit of each
        point's `value` (`m_per_beat`, `w_per_bpm`, `pct`, `mps`, `w`, `bpm`, `s`). `better`
        says which direction is progress. `trend` is a Theil-Sen fit and is `null` when
        `withheld` says why: `too_few_sessions` (fewer than `min_sessions`) or
        `water_moves_the_boat` (no line is drawn from speed on the water, where current and wind
        move a boat more than form does). Always report the basis: the type, the dates, the
        number of sessions and what was held constant. Each point carries `confounders` --
        climbing per kilometre and whether it was indoors -- so mention them when they differ.
        An outdoor run's confounders also carry `speed_mps` and `grade_adjusted_speed_mps`, both
        over the same moving samples: the second is what the same effort would have covered on
        level ground by Minetti et al.'s 2002 curve (elite mountain runners), an estimate shown
        beside the measurement and never fitted; `null` indoors, without altitude, or for any
        sport but running.
        `excluded` lists sessions of the type that could not be measured, with the reason. Without
        dates the window is the year ending at the type's newest session.
        """
        try:
            return plain(
                progress.progress_trend(
                    database,
                    sport=sport,
                    session_type=session_type,
                    metric=metric,
                    since=since,
                    until=until,
                )
            )
        except progress.ProgressError as error:
            raise ToolError(error.code) from None

    @tool(annotations=READ, structured_output=True)
    def weekly_load(
        weeks: Annotated[int, Field(ge=1, le=training.MAXIMUM_WEEKS)] = 8,
    ) -> dict[str, Any]:
        """Plain sums of recorded activities per week (Monday to Sunday) and per sport.

        Count, duration_s, distance_m and elevation_gain_m, for the given number of weeks ending
        with the current one, which is marked `complete: false`. Every week is listed, including
        one with nothing recorded. These are sums, not a training-load or fitness score.
        """
        return plain(training.weekly_load(database, weeks=weeks, today=today()))

    # -- recovery and body weight --------------------------------------------------------------

    @tool(name="recovery_trend", annotations=READ, structured_output=True)
    def recovery_trend_tool(
        metric: Annotated[str, Field(description="One of: " + ", ".join(RECOVERY_METRICS))],
        days: Annotated[int, Field(ge=1, le=MAXIMUM_WINDOW_DAYS)] = 90,
    ) -> dict[str, Any]:
        """One recovery metric over a window of days ending today: every measured day, and a
        robust trend line only when there are enough measured days for one.

        `better` says which direction is good for this metric. Below the minimum number of days
        `trend` is null and `needed` says how many are required: report that, do not draw your
        own conclusion from the points.
        """
        if metric not in RECOVERY_METRICS:
            raise ToolError("unknown_metric")
        return plain(recovery_trend(database, metric, days=days, today=today()))

    @tool(name="weight_trend", annotations=READ, structured_output=True)
    def weight_trend_tool(
        days: Annotated[int, Field(ge=1, le=MAXIMUM_WINDOW_DAYS)] = 90,
    ) -> dict[str, Any]:
        """Body weight in kg over a window of days ending today, one figure per day, with a robust
        trend only above the minimum number of days. Neither direction is called better."""
        return plain(weight_trend(database, days=days, today=today()))

    # -- nutrition ------------------------------------------------------------------------------

    @tool(name="daily_balance", annotations=READ, structured_output=True)
    def daily_balance_tool(
        days: Annotated[int, Field(ge=1, le=MAXIMUM_WINDOW_DAYS)] = 7,
        last: Day | None = None,
    ) -> dict[str, Any]:
        """Energy eaten against energy burned, day by day, in kcal; balance = eaten - burned.

        Burned is Garmin's own estimate for the day. A day has a balance only when `gaps` is
        empty: `not_logged` (nothing in the diary, which is not the same as nothing eaten),
        `no_expenditure` (no figure from Garmin) or `day_not_over`. The summary covers only
        `counted_days`. `intake_estimated_kcal` is how much of the energy eaten was guessed.
        """
        return plain(daily_balance(database, last=last or today(), days=days, today=today()))

    @tool(annotations=READ, structured_output=True)
    def nutrition_day(day: Day | None = None) -> dict[str, Any]:
        """One day of the nutrition diary: every meal slot (with its meal_slot_id) and its
        entries, the day's totals, the target in force and the water drunk.

        Totals keep `estimated_kcal` (guessed) apart from the rest; report them separately.
        Entries with `estimated: true` and `confirmed: false` are guesses the person has not yet
        accepted.
        """
        return plain(diary.day_diary(database, day or today()))

    @tool(annotations=READ, structured_output=True)
    def search_food(
        query: Annotated[str, Field(min_length=1, max_length=200)],
        limit: Annotated[int, Field(ge=1, le=diary.SEARCH_LIMIT)] = 20,
    ) -> dict[str, Any]:
        """Search the person's own products by name or brand, and the imported product
        catalogue if there is one. A product is found when every word of the query is in its
        name or brand.

        `products` can be logged at once with `log_food` by food_item_id. `catalogue` holds
        candidates only: look one up with `lookup_ean` by its barcode to make it a product first.
        When no own product has every word, `near` lists own products that have some of them,
        most words first, each with the `matched_words` it was found by. These are candidates,
        not matches: a product stored under another language's name shares only its brand with
        the question. Use one only when it is plainly the product the person means and say which
        product you used; otherwise ask. Figures are per 100 g. All three lists empty means no
        such product is stored.
        """
        return plain(
            {
                "products": diary.search_food(database, query, limit),
                "catalogue": off_import.search_catalogue(database, query, limit),
                "near": diary.search_food_near(database, query, limit),
            }
        )

    @tool(annotations=LOOKUP, structured_output=True)
    def lookup_ean(
        ean: Annotated[str, Field(min_length=6, max_length=20, description="A barcode.")],
    ) -> dict[str, Any]:
        """Find a product by barcode: the person's own products first, then the imported
        catalogue, then Open Food Facts (online mode only). A product found is stored as the
        person's own, so it can be logged with `log_food` by its food_item_id.
        """
        live = state()
        current = live.settings
        client = None if current.offline else getattr(live, "http_client", None)
        limiter = None if current.offline else getattr(live, "off_limiter", None)
        try:
            product, origin = off_client.lookup_ean(
                database, client, ean, limiter=limiter, language=current.language
            )
        except off_client.OffError as error:
            raise ToolError(error.code) from None
        return plain({"product": product, "origin": origin})

    @tool(annotations=WRITE, structured_output=True)
    def log_food(
        day: Day,
        meal_slot_id: int,
        grams: Annotated[float, Field(gt=0, le=5000)],
        food_item_id: int | None = None,
        recipe_id: int | None = None,
    ) -> dict[str, Any]:
        """Log a portion of a stored product (food_item_id) or of a recipe (recipe_id), in grams.

        Give exactly one of the two. There are no energy or macronutrient arguments: the server
        computes them from the stored product or recipe. Find a product with `search_food` or
        `lookup_ean`, and a meal_slot_id with `nutrition_day`.
        """
        if (food_item_id is None) == (recipe_id is None):
            raise ToolError("give_a_product_or_a_recipe")
        try:
            if food_item_id is not None:
                entry = diary.log_food(
                    database,
                    day=day,
                    meal_slot_id=meal_slot_id,
                    food_item_id=food_item_id,
                    grams=grams,
                )
            else:
                assert recipe_id is not None
                entry = diary.log_recipe(
                    database, day=day, meal_slot_id=meal_slot_id, recipe_id=recipe_id, grams=grams
                )
        except diary.DiaryError as error:
            raise ToolError(error.code) from None
        return plain(entry)

    @tool(annotations=WRITE, structured_output=True)
    def log_food_estimate(
        day: Day,
        meal_slot_id: int,
        name: Annotated[str, Field(min_length=1, max_length=200)],
        grams: Annotated[float, Field(gt=0, le=diary.ESTIMATE_MAX_GRAMS)],
        kcal_100g: Annotated[float, Field(ge=0, le=diary.ESTIMATE_MAX_KCAL_100G)],
        protein_100g: Annotated[float, Field(ge=0, le=100)],
        carbs_100g: Annotated[float, Field(ge=0, le=100)],
        fat_100g: Annotated[float, Field(ge=0, le=100)],
        basis: Annotated[
            str,
            Field(min_length=3, max_length=500, description="What the estimate rests on."),
        ],
    ) -> dict[str, Any]:
        """Store a guessed portion, for a dish that is in no stored product or recipe.

        The only way an estimate may be written. Figures are per 100 g; the portion's own are
        computed from them and `grams`. The entry is stored as estimated and stays unconfirmed
        until the person accepts or corrects it. Use it only when the person asked for an
        estimate or agreed to one, and no product fits. When they have not, and `search_food`
        finds nothing, ask first rather than guess. When they have, the per-100 g figures are
        yours to estimate from what such a dish usually contains: do not ask the person for
        them. Say in `basis` what the guess rests on. Find a meal_slot_id with `nutrition_day`.
        """
        try:
            entry = diary.log_food_estimate(
                database,
                day=day,
                meal_slot_id=meal_slot_id,
                name=name,
                grams=grams,
                kcal_100g=kcal_100g,
                protein_100g=protein_100g,
                carbs_100g=carbs_100g,
                fat_100g=fat_100g,
                basis=basis,
            )
        except diary.DiaryError as error:
            raise ToolError(error.code) from None
        return plain(entry)

    @tool(name="log_weight", annotations=WRITE, structured_output=True)
    def log_weight_tool(
        day: Day,
        kg: Annotated[float, Field(gt=0, lt=500)],
        body_fat_pct: Annotated[float | None, Field(ge=0, le=100)] = None,
    ) -> dict[str, Any]:
        """Record the person's own body weight for a day, in kg, replacing their own earlier
        figure for that day. A figure synced from a scale is kept beside it, not overwritten."""
        try:
            entry = log_weight(database, day=day, kg=kg, body_fat_pct=body_fat_pct, today=today())
        except WeightError as error:
            raise ToolError(error.code) from None
        return plain(entry)

    @tool(annotations=WRITE, structured_output=True)
    def log_water(
        day: Day,
        ml: Annotated[int, Field(gt=0, le=5000)],
    ) -> dict[str, Any]:
        """Record a drink of water, in millilitres."""
        return plain(diary.log_water(database, day=day, ml=ml))

    # -- a question no tool anticipated ----------------------------------------------------------

    @tool(annotations=READ, structured_output=True)
    def query_sql(
        sql: Annotated[
            str,
            Field(min_length=1, max_length=MAX_SQL_CHARS, description="One SELECT statement."),
        ],
        limit: Annotated[int, Field(ge=1, le=MAX_ROWS)] = 100,
    ) -> dict[str, Any]:
        """Run one read-only SELECT over the person's own tables, for a question no other tool
        answers. Prefer the other tools: they apply the rules this one cannot.

        Tables are named without a schema; `DESCRIBE <table>` lists a table's columns. Units are
        in the column names (`distance_m`, `duration_s`, `kcal`). Activity records carry no
        positions here. File access, other databases, settings and writes are refused, and so
        is any construct the checker does not know. The answer is cut at `limit` rows or about
        200 kB, and a query running longer than 5 s is stopped; `truncated` says when.
        """
        try:
            return run_query(database, sql, limit=limit)
        except QueryError as error:
            raise ToolError(
                f"{error.code}: {error.detail}" if error.detail else error.code
            ) from None

    return server
