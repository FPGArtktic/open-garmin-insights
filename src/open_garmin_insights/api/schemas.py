"""Response models for the HTTP API.

The backend returns error codes and data, never translated sentences: the frontend owns every
user-visible string.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class HealthResponse(BaseModel):
    """Answer of ``GET /api/health``; also used by the CI smoke test."""

    status: Literal["ok"] = "ok"
    version: str
    schema_version: int
    offline: bool
    database_ready: bool


class MetaResponse(BaseModel):
    """Everything the frontend needs on first paint."""

    version: str
    schema_version: int
    language: str
    languages: list[str]
    units: str
    unit_systems: list[str]
    offline: bool
    timezone: str
    mcp_endpoint: str
    documents_dir: str
    backup_dir: str
    data_dir: str
    #: Computed once at start-up; ``None`` when there is nothing to offer.
    arrived: ArrivedBackup | None = None
    schedule: ScheduleStatusResponse | None = None


class ScheduleStatusResponse(BaseModel):
    """What the backup schedule is doing, for the Data screen to say out loud.

    ``code`` rather than a sentence: the backend returns error codes and data, never translated
    prose, so the frontend has the sentence in both languages. ``needs_password`` is a state of
    its own and not a failure -- a mirrored folder with no stored password is a thing the user
    has not finished setting up, and reporting it as an error would read as a bug.
    """

    state: str
    schedule: str
    next_due: datetime | None = None
    last_run: datetime | None = None
    code: str | None = None
    runs: int = 0


class ArrivedBackup(BaseModel):
    """A backup in the folder that this computer did not put there.

    Served at first paint because the offer belongs to starting up, not to one screen. Both
    figures come from the plaintext header, so an encrypted backup is described without a
    password. ``too_new`` means the restore endpoint would refuse it: say "update first" rather
    than offer something that cannot work.
    """

    filename: str
    created_at: datetime
    schema_version: int
    too_new: bool


class SettingsResponse(BaseModel):
    language: str
    units: str
    offline: bool
    timezone: str
    sync_interval_hours: int
    backfill_days: int
    llm_backend: str
    llm_model: str
    llm_base_url: str
    claude_model: str
    llm_extra_instructions: str
    backup_schedule: str
    backup_dir: str
    backup_keep: int
    backup_encrypt_local: bool
    privacy_radius_m: int


class SettingsUpdate(BaseModel):
    """Every field optional: the UI sends only what changed."""

    language: Literal["en", "pl"] | None = None
    units: Literal["metric", "imperial"] | None = None
    offline: bool | None = None
    timezone: str | None = None
    sync_interval_hours: int | None = Field(default=None, ge=1, le=168)
    backfill_days: int | None = Field(default=None, ge=1, le=3650)
    llm_backend: Literal["claude", "openai_compatible", "none"] | None = None
    llm_model: str | None = None
    llm_base_url: str | None = None
    claude_model: str | None = Field(default=None, max_length=200)
    #: Appended after the fixed rules, which it cannot replace. Bounded because it is sent with
    #: every request, and a local model's context is small.
    llm_extra_instructions: str | None = Field(default=None, max_length=2000)
    backup_schedule: Literal["off", "daily", "weekly"] | None = None
    backup_dir: str | None = None
    backup_keep: int | None = Field(default=None, ge=1, le=365)
    backup_encrypt_local: bool | None = None
    #: 0 is off. The screen asks before sending it; the API takes the person's word.
    privacy_radius_m: int | None = Field(default=None, ge=0, le=5000)


class ModelsRequest(BaseModel):
    """Which endpoint to ask.

    The address is sent rather than read from the settings because the button is pressed on a
    field the user is still typing in: asking about the saved address would answer about the old
    one, and making them save first would store an address nobody has checked yet. Empty means
    "the one that is saved", for a client that has no field of its own.
    """

    base_url: str = ""


class DiscoveredModel(BaseModel):
    """One model an endpoint offers.

    Only ``id`` is ever present: one measured runtime returned nothing else. ``loaded`` is
    three-valued on purpose -- ``null`` is an endpoint that did not say, which is not the same as
    one that said no.
    """

    id: str
    name: str = ""
    description: str = ""
    loaded: bool | None = None


class ModelsResponse(BaseModel):
    """What an endpoint offered, and where that was asked.

    ``measured`` is false for every model and will stay false until the `llm` conformance suite
    has been run against it. "This model cannot call tools" is the most useful thing to know
    before downloading several gigabytes, and an unmeasured model is shown as unmeasured rather
    than as working.
    """

    endpoint: str
    models: list[DiscoveredModel]
    measured: bool = False


class ErrorResponse(BaseModel):
    """A machine-readable code plus optional context; never a translated sentence."""

    code: str
    detail: dict[str, str] | None = None


class MealSlot(BaseModel):
    meal_slot_id: int
    name: str
    position: int
    #: How many diary entries the meal holds, on every day together. A meal with any cannot be
    #: removed, and the Settings screen says so instead of offering a button.
    entries: int


class MealSlotName(BaseModel):
    """A meal's name. Spaces are tidied and the name compared without regard to case."""

    name: str = Field(min_length=1, max_length=40)


class MealSlotOrder(BaseModel):
    """Every meal's id, in the order wanted; each exactly once."""

    meal_slot_ids: list[int] = Field(min_length=1, max_length=100)


#: Every type a session can have; ``analytics.classify.SESSION_TYPES``. ``unclassified`` is an
#: answer, not a gap.
SessionTypeName = Literal[
    "recovery", "easy", "long", "tempo", "threshold", "intervals", "sprint", "race", "unclassified"
]


class ActivitySummary(BaseModel):
    """One row of the activities table. Units are in the names, as everywhere."""

    activity_id: str
    sport: str
    sub_sport: str | None = None
    name: str | None = None
    start_time: datetime
    local_date: date
    duration_s: float | None = None
    moving_duration_s: float | None = None
    distance_m: float | None = None
    elevation_gain_m: float | None = None
    avg_hr_bpm: int | None = None
    max_hr_bpm: int | None = None
    avg_speed_mps: float | None = None
    max_speed_mps: float | None = None
    kcal: int | None = None
    has_records: bool = False
    #: The type that counts: the athlete's when they set one, else the rules'. ``None`` for a
    #: sport the rules do not type.
    session_type: SessionTypeName | None = None
    session_type_overridden: bool = False


class SessionTypeItem(BaseModel):
    """One session's type, the rules' own answer beside the athlete's, and why.

    ``rule`` names the rule that fired; ``features`` are the figures it read from the session and
    ``thresholds`` the athlete's own levels it compared them with, both with units in the keys.
    The window is the athlete's earlier sessions of the same sport those levels came from.
    """

    activity_id: str
    sport: str
    local_date: date
    name: str | None = None
    session_type: SessionTypeName | None = None
    rules_type: SessionTypeName | None = None
    override_type: SessionTypeName | None = None
    rule: str | None = None
    features: dict[str, Any] = Field(default_factory=dict)
    thresholds: dict[str, Any] = Field(default_factory=dict)
    window_first_day: date | None = None
    window_last_day: date | None = None
    window_sessions: int | None = None
    classifier_version: int | None = None


class SessionTypeAnswer(SessionTypeItem):
    """One session's type, with what every answer is relative to."""

    window_days: int
    min_sessions: int


class SessionTypePage(BaseModel):
    """Typed sessions, newest first. ``counts`` divides every session matching the filters other
    than the type, so a page of one type still shows how the rest divide."""

    total: int
    limit: int
    offset: int
    counts: dict[str, int]
    items: list[SessionTypeItem]
    window_days: int
    min_sessions: int
    classifier_version: int


ProgressMetric = Literal[
    "efficiency", "decoupling", "block_efficiency", "work_rate", "hr_recovery", "race_time"
]


class ProgressPoint(BaseModel):
    """One session in a series: its value, the figures behind it, and what might confound it.

    ``figures`` and ``confounders`` carry their units in their keys (``block_speed_mps``,
    ``elevation_gain_per_km_m``); which keys appear depends on the metric.
    """

    activity_id: str
    local_date: date
    name: str | None
    overridden: bool
    value: float
    figures: dict[str, Any]
    confounders: dict[str, Any]


class ProgressSeries(BaseModel):
    """Sessions comparable with each other, and a line only when enough of them earned one.

    ``held_constant`` says what every session in the series shares -- the measure, indoor or
    out, the rep length or the race distance -- and ``unit`` names the unit of ``value``.
    ``trend`` is ``None`` when ``withheld`` says why: too few sessions, or a speed-derived
    figure on the water.
    """

    held_constant: dict[str, Any]
    unit: Literal["m_per_beat", "w_per_bpm", "pct", "mps", "w", "bpm", "s"]
    points: list[ProgressPoint]
    sessions: int
    first_day: date
    last_day: date
    trend: TrendFit | None = None
    withheld: Literal["too_few_sessions", "water_moves_the_boat"] | None = None


ProgressExclusionReason = Literal[
    "too_little_heart_rate",
    "no_threshold",
    "no_sustained_block",
    "segments_need_speed_or_power",
    "no_work_segments",
    "too_few_recoveries",
    "no_distance",
]


class ProgressExcluded(BaseModel):
    """A session of the type that could not be measured, and why. Listed, never dropped."""

    activity_id: str
    local_date: date
    name: str | None
    overridden: bool
    reason: ProgressExclusionReason


class ProgressAnswer(BaseModel):
    """One metric across one sport's sessions of one type, in comparable series."""

    sport: str
    session_type: SessionTypeName
    metric: ProgressMetric
    metrics: list[ProgressMetric]
    better: Literal["higher", "lower"]
    first_day: date | None
    last_day: date | None
    min_sessions: int
    series: list[ProgressSeries]
    excluded: list[ProgressExcluded]


class ProgressCatalogue(BaseModel):
    """Each typed sport with its sessions per type, each type's metrics, and the minimum."""

    sports: list[dict[str, Any]]
    metrics: dict[str, list[ProgressMetric]]
    better: dict[str, Literal["higher", "lower"]]
    min_sessions: int


class SessionTypeChange(BaseModel):
    """The athlete's own type for a session, or ``null`` to go back to the rules' answer.

    A plain string rather than the list of types, so an unknown one is refused with the code
    ``session_type_unknown`` like every other refusal, not with a validation dump.
    """

    session_type: str | None = Field(default=None, max_length=32)


class ActivityPage(BaseModel):
    """A page of activities. The API paginates; the table never loads everything."""

    total: int
    limit: int
    offset: int
    items: list[ActivitySummary]


class ActivityLap(BaseModel):
    lap_index: int
    start_time: datetime | None = None
    duration_s: float | None = None
    distance_m: float | None = None
    avg_hr_bpm: int | None = None
    max_hr_bpm: int | None = None
    avg_speed_mps: float | None = None
    avg_power_w: int | None = None
    avg_cadence_rpm: float | None = None
    elevation_gain_m: float | None = None
    kcal: int | None = None


class HeartRateZone(BaseModel):
    zone_index: int
    lower_bpm: int | None = None
    upper_bpm: int | None = None
    duration_s: float | None = None


class ActivityRecordSeries(BaseModel):
    """The time series, already aggregated to at most about 2 000 points.

    A column is absent entirely when the sport did not record it: a pool swim has
    no speed and no position, and a walk without a power meter has no power.
    """

    elapsed_s: list[float] = Field(default_factory=list)
    hr_bpm: list[float | None] | None = None
    speed_mps: list[float | None] | None = None
    altitude_m: list[float | None] | None = None
    distance_m: list[float | None] | None = None
    cadence_rpm: list[float | None] | None = None
    power_w: list[float | None] | None = None
    sampled_from: int = 0
    #: The last record's time. Each drawn x is the first time in its bucket, so the last one
    #: can stop short of the end; a selection dragged to the edge reaches this instead.
    last_elapsed_s: float | None = None


class RangeSummary(BaseModel):
    """What a stretch of one activity was, computed over its stored records (``selection``).

    ``start_s`` and ``end_s`` are the records the stretch snapped to, which the interface shows
    instead of the range it asked for. Fewer than two records is no stretch: every figure that
    needs an interval is ``null`` and ``record_count`` says why.
    """

    activity_id: str
    requested_start_s: float
    requested_end_s: float
    start_s: float | None = None
    end_s: float | None = None
    record_count: int = 0
    elapsed_s: float | None = None
    moving_s: float | None = None
    distance_m: float | None = None
    moving_distance_m: float | None = None
    avg_speed_mps: float | None = None
    avg_hr_bpm: float | None = None
    avg_cadence_rpm: float | None = None
    avg_power_w: float | None = None
    avg_temperature_c: float | None = None
    start_altitude_m: float | None = None
    end_altitude_m: float | None = None
    elevation_gain_m: float | None = None
    elevation_loss_m: float | None = None
    hr_zones: list[HeartRateZone] = Field(default_factory=list)
    lap_indexes: list[int] = Field(default_factory=list)


class RouteBounds(BaseModel):
    """The box around the points sent, never around the hidden ones."""

    south_deg: float
    west_deg: float
    north_deg: float
    east_deg: float


class RouteTrack(BaseModel):
    """One entry per point, in recorded order; a new line starts where ``segment`` changes."""

    latitude_deg: list[float] = Field(default_factory=list)
    longitude_deg: list[float] = Field(default_factory=list)
    elapsed_s: list[float] = Field(default_factory=list)
    altitude_m: list[float | None] = Field(default_factory=list)
    distance_m: list[float | None] = Field(default_factory=list)
    moving_s: list[float | None] = Field(default_factory=list)
    ascent_m: list[float | None] = Field(default_factory=list)
    segment: list[int] = Field(default_factory=list)


class RouteTotals(BaseModel):
    """The activity's own figures, the ones the counters of a route video finish on."""

    distance_m: float | None = None
    moving_s: float | None = None
    ascent_m: float | None = None
    #: The average speed the activity screen shows, which the watch may have taken over its timer
    #: rather than over the moving time, so it is passed on rather than recomputed.
    avg_speed_mps: float | None = None


class RouteAnswer(BaseModel):
    """An activity's positions, with every point near either end already taken out.

    ``positioned_records`` is 0 for an activity with no positions at all; ``hidden_records``
    equal to it means the whole route lies inside the radius, and the track is empty.
    """

    activity_id: str
    privacy_radius_m: float
    positioned_records: int
    hidden_records: int
    sampled_from: int
    segments: int
    bounds: RouteBounds | None = None
    track: RouteTrack
    totals: RouteTotals = Field(default_factory=RouteTotals)


class RouteExportResponse(BaseModel):
    """Where a route video or image landed, so the page can say so and open the folder."""

    filename: str
    directory: str
    kind: Literal["mp4", "webm", "png"]
    bytes: int


class RecordingFlag(BaseModel):
    """Why a set or a length looks impossible, with the figure and what it was held to.

    `limit` for a set, `median` and `ratio` for a length, so the interface can state the reason in
    numbers rather than only call the recording odd.
    """

    code: str
    value: float
    limit: float | None = None
    median: float | None = None
    ratio: float | None = None


class StrengthSet(BaseModel):
    """One set as the watch wrote it, beside what the athlete said about it.

    `weight_kg` is the file's load and is null where the file had none or 0. `load_kg` and
    `exercise_label` are the athlete's own; `effective_load_kg` is the one that counts and
    `load_source` says whose it is. `watch_suggestion` is the watch's guess at the exercise,
    worded as one: its `category` array does not identify the exercise.
    """

    set_index: int
    set_type: str | None = None
    start_time: datetime | None = None
    duration_s: float | None = None
    repetitions: int | None = None
    weight_kg: float | None = None
    watch_category: list[str | None] | None = None
    watch_suggestion: list[str] = Field(default_factory=list)
    exercise_label: str | None = None
    load_kg: float | None = None
    effective_load_kg: float | None = None
    load_source: Literal["athlete", "watch"] | None = None
    excluded: bool = False
    edited_at: datetime | None = None
    flags: list[RecordingFlag] = Field(default_factory=list)


class StrengthSummary(BaseModel):
    """Totals over the sets not excluded. `volume_kg` is null when no set carries a load."""

    sets: int
    active_sets: int
    repetitions: int
    time_under_load_s: float
    rest_s: float
    work_to_rest_ratio: float | None = None
    total_reps_reported: int | None = None
    volume_kg: float | None = None
    loaded_sets: int
    unloaded_sets: int
    flagged_sets: int
    excluded_sets: int


class StrengthSets(BaseModel):
    activity_id: str
    sport: str | None = None
    sub_sport: str | None = None
    sets: list[StrengthSet] = Field(default_factory=list)
    summary: StrengthSummary
    basis: dict[str, Any] = Field(default_factory=dict)


class PoolLength(BaseModel):
    """One length as the watch detected it: a turn it saw, not a measured pool length.

    `swolf` is the length's seconds plus its strokes, computed at import, and only for an active
    length. `speed_mps` is the pool length over the length's seconds. An idle length is rest.
    """

    length_index: int
    length_type: str | None = None
    start_time: datetime | None = None
    duration_s: float | None = None
    strokes: int | None = None
    swim_stroke: str | None = None
    cadence_spm: float | None = None
    swolf: float | None = None
    speed_mps: float | None = None
    excluded: bool = False
    edited_at: datetime | None = None
    flags: list[RecordingFlag] = Field(default_factory=list)


class SwimFigures(BaseModel):
    """Seconds, strokes, SWOLF and, given a pool length, distance and speed over some lengths."""

    lengths: int
    duration_s: float
    strokes: int
    avg_strokes: float | None = None
    avg_swolf: float | None = None
    distance_m: float | None = None
    speed_mps: float | None = None


class StrokeFigures(SwimFigures):
    swim_stroke: str


class PoolSummary(SwimFigures):
    """Totals over the active lengths not excluded, and the rest taken between them.

    `length_messages` is how many lengths the file lists, `num_lengths_reported` what the session
    itself claims; they disagree often enough that both are shown.
    """

    idle_lengths: int
    rest_s: float
    length_messages: int
    num_lengths_reported: int | None = None
    flagged_lengths: int
    excluded_lengths: int


class PoolLengths(BaseModel):
    activity_id: str
    sport: str | None = None
    sub_sport: str | None = None
    pool_length_m: float | None = None
    pool_length_unit: str | None = None
    lengths: list[PoolLength] = Field(default_factory=list)
    summary: PoolSummary
    by_stroke: list[StrokeFigures] = Field(default_factory=list)
    basis: dict[str, Any] = Field(default_factory=dict)


class SetChange(BaseModel):
    """The athlete's own answers for one set, all three replaced at once.

    A label of only spaces is no label. A load is in kilograms whatever the display shows.
    """

    exercise_label: str | None = Field(default=None, max_length=200)
    load_kg: float | None = Field(default=None, gt=0, le=1000)
    excluded: bool = False


class LengthChange(BaseModel):
    excluded: bool


class ActivityDetail(BaseModel):
    activity: ActivitySummary
    laps: list[ActivityLap] = Field(default_factory=list)
    hr_zones: list[HeartRateZone] = Field(default_factory=list)
    series: ActivityRecordSeries = Field(default_factory=ActivityRecordSeries)
    has_route: bool = False
    session_type: SessionTypeAnswer | None = None
    #: Present only when the file carried sets, or lengths: a run has neither, and an activity
    #: imported before they were stored has none until its file is uploaded again.
    strength: StrengthSets | None = None
    pool: PoolLengths | None = None


class ImportedFile(BaseModel):
    """What happened to one uploaded file."""

    filename: str
    result: Literal["imported", "duplicate", "unsupported", "error"]
    detail: str | None = None
    activity_id: str | None = None


class ImportLogEntry(BaseModel):
    """One line of the import history, as `import_log` recorded it.

    Kept apart from `ImportedFile` although the fields overlap: that one is what an upload just
    did, this one is what some upload did once, and only this one carries a time. Merging them
    would make the time optional on a report that always happens now.
    """

    import_log_id: int
    kind: str
    filename: str | None = None
    result: Literal["imported", "duplicate", "unsupported", "error"]
    detail: str | None = None
    activity_id: str | None = None
    finished_at: datetime | None = None


class ImportHistory(BaseModel):
    """The most recent imports, newest first, with how many there are in all."""

    entries: list[ImportLogEntry] = Field(default_factory=list)
    total: int = 0
    imported: int = 0
    duplicates: int = 0
    unsupported: int = 0
    errors: int = 0


class ImportReport(BaseModel):
    """The per-file result list the Data screen shows after an upload."""

    files: list[ImportedFile]
    imported: int = 0
    duplicates: int = 0
    unsupported: int = 0
    errors: int = 0


class WatchFolders(BaseModel):
    """Where a mounted watch might be, and the folder last imported from.

    ``suggestions`` is a convenience and nothing more. An empty list means nothing was found
    where the application looks; it never means no watch is connected, because a watch held by a
    desktop MTP client is invisible to this process.
    """

    suggestions: list[str]
    last_used: str


class WatchImport(BaseModel):
    """The folder to import from: a volume root, or the ``Activity`` folder inside it."""

    folder: str


class ExportTable(BaseModel):
    """One table, as the export sees it."""

    table: str
    rows: int
    filename: str | None = None


class ExportTableList(BaseModel):
    """What an export would write, and where it would land."""

    tables: list[ExportTable]
    directory: str
    total_rows: int


class ExportRequest(BaseModel):
    """A request to write one archive.

    ``tables`` empty means every table. ``acknowledged`` must be true: the file is unencrypted
    and holds every GPS position in the database, so a caller states that the user was told.
    """

    format: Literal["csv", "json"] = "csv"
    tables: list[str] = Field(default_factory=list)
    acknowledged: bool = False


class ExportResultResponse(BaseModel):
    """Where the archive landed and what went into it. SI units, as everywhere."""

    filename: str
    directory: str
    format: Literal["csv", "json"]
    schema_version: int
    created_at: datetime
    total_rows: int
    tables: list[ExportTable]


class BackupFile(BaseModel):
    """One file in the backup folder, as it can be described without a password."""

    filename: str
    size_bytes: int
    created_at: datetime
    encrypted: bool
    directory: str | None = None
    """Which folder it is in, **only when that is not the backup folder on screen**.

    There is a second one when the backup folder is synchronised: copies the application takes by
    itself go under the data directory instead, and so does an uploaded file, because neither may
    be handed to a sync client unencrypted. Both are listed and both can be restored from.
    """


class BackupFolder(BaseModel):
    """What is in the backup folder, which file is the newest, and what this build understands.

    ``schema_version`` is this build's own, not any file's. It is here because comparing it with
    a backup's is the only reason either number is worth showing: a lower one means the restore
    will migrate the backup forward, and a higher one means the file cannot be restored at all.
    """

    directory: str
    files: list[BackupFile]
    newest: str | None = None
    schema_version: int
    synchronised_by: str | None = None
    """The sync client that appears to mirror this folder, or ``None``.

    Best effort, and the screen must word it that way. It changes what the interface may offer:
    a backup written here leaves the computer, so it is encrypted or it is refused.
    """
    synchronised_because: str | None = None
    """Why the folder was taken for a synchronised one, in words a person can check.

    A guess the user cannot see the reasoning behind is one they cannot correct.
    """


class BackupRequest(BaseModel):
    """A request to write one backup.

    ``password`` empty means no password. ``acknowledged`` is required **only** for an
    unencrypted backup: its Parquet files are readable by anything, GPS positions included, so
    the same warning applies as to the plain export. An encrypted backup is the safe case and
    needs no acknowledgement.
    """

    password: str = ""
    acknowledged: bool = False


class BackupPasswordState(BaseModel):
    """Whether a password is stored for the schedule, and whether the keyring could be asked.

    Never the password itself, and no way to check one: a caller that wants to know whether a
    password is right has to write a backup with it. `state` is the keyring's own state, so
    "the store refused us" is never shown as "you have not set one".
    """

    state: str
    stored: bool


class BackupPasswordRequest(BaseModel):
    """A password for the schedule to use, and the consent that storing it requires.

    **Every field is defaulted and every refusal happens in the handler.** A field whose absence
    is a validation error puts pydantic's `input` -- for a missing field, the whole body, this
    password included -- into the error, and `min_length` would put the password there on its
    own. The length is therefore checked in the handler, through `crypto.check_password`, so
    there is one rule and one code. See `docs/ai/PITFALLS.md`, "A rejected body put the password
    in the log".
    """

    password: str = ""
    consent: bool = False


class BackupWrittenResponse(BaseModel):
    """Where the backup landed and what went into it."""

    filename: str
    directory: str
    size_bytes: int
    encrypted: bool
    schema_version: int
    created_at: datetime
    total_rows: int
    tables: dict[str, int]


class BackupInspectRequest(BaseModel):
    """A request to read one backup's manifest. A name in the backup folder, never a path."""

    filename: str
    password: str = ""
    #: Which of the two folders the caller means, when a name is in both. The listing says which
    #: folder each file is in, so a screen can pass what the row it drew actually held. It is a
    #: preference and not a restriction: the other folder is still tried, so a caller that sends
    #: nothing -- an MCP client, a script -- reaches every file exactly as before.
    elsewhere: bool = False


class BackupSeenRequest(BaseModel):
    """A request to stop offering one backup. Named exactly as inspect and restore name one."""

    filename: str
    elsewhere: bool = False


class BackupSummary(BaseModel):
    """What a backup says about itself, for the confirmation before a restore."""

    filename: str
    encrypted: bool
    app_version: str
    schema_version: int
    created_at: datetime
    total_rows: int
    tables: dict[str, int]
    verified: bool


class RestoreRequest(BaseModel):
    """A request to restore. ``acknowledged`` is always required: a restore replaces everything."""

    filename: str
    password: str = ""
    acknowledged: bool = False
    #: As on :class:`BackupInspectRequest`, and for the same reason: the file confirmed in the
    #: dialog has to be the file restored.
    elsewhere: bool = False


class RestoreResponse(BaseModel):
    """What was put back, and the copy that was saved first."""

    total_rows: int
    tables: dict[str, int]
    schema_version_restored: int
    schema_version_now: int
    safety_backup: str | None = None
    safety_backup_directory: str | None = None
    """Where the copy went, but **only when that is not the backup folder on screen**.

    It moves when the backup folder is one a sync client mirrors and the copy would have been
    written unencrypted. A name alone would then send the user looking in a folder the file is
    not in, which for the one file that undoes a restore is the worst place to be vague.
    """


class SleepDay(BaseModel):
    """One night. Every figure may be missing: a watch taken off at night records none of them."""

    day: date
    start_time: datetime | None = None
    end_time: datetime | None = None
    duration_s: float | None = None
    deep_s: float | None = None
    light_s: float | None = None
    rem_s: float | None = None
    awake_s: float | None = None
    sleep_score: int | None = None
    avg_hr_bpm: int | None = None
    avg_spo2_pct: float | None = None
    avg_respiration_brpm: float | None = None
    avg_hrv_ms: float | None = None
    restless_count: int | None = None
    source: str


class HrvDay(BaseModel):
    """Heart-rate variability for one night, with the athlete's own baseline range.

    ``status`` is a code from the source (``balanced``, ``unbalanced``, ``low``, ...), not a
    sentence: the frontend translates it and shows an unknown code as it came.
    """

    day: date
    last_night_avg_ms: float | None = None
    last_night_5min_high_ms: float | None = None
    weekly_avg_ms: float | None = None
    baseline_low_ms: float | None = None
    baseline_high_ms: float | None = None
    status: str | None = None
    source: str


class DailySummary(BaseModel):
    """One day of all-day figures: steps, resting pulse, stress, body battery."""

    day: date
    steps: int | None = None
    distance_m: float | None = None
    floors_climbed: int | None = None
    active_kcal: int | None = None
    total_kcal: int | None = None
    resting_hr_bpm: int | None = None
    min_hr_bpm: int | None = None
    max_hr_bpm: int | None = None
    avg_stress: int | None = None
    max_stress: int | None = None
    body_battery_min: int | None = None
    body_battery_max: int | None = None
    intensity_minutes_moderate: int | None = None
    intensity_minutes_vigorous: int | None = None
    spo2_avg_pct: float | None = None
    respiration_avg_brpm: float | None = None
    source: str


class TrendPoint(BaseModel):
    """One measured day. The day is sent, never an index, so a gap stays a gap."""

    day: date
    value: float


class TrendFit(BaseModel):
    """A robust straight line through the points, present only when enough days carry a value.

    ``span_days`` is the distance between the first and the last measured day. It is not the
    window: a 90-day window over forty days of rows spans 39 days, and ``change_over_span`` is
    the change across those 39 -- labelling it with the window would overstate it.
    """

    slope_per_day: float
    first_value: float
    last_value: float
    span_days: int
    change_over_span: float


class MetricTrend(BaseModel):
    """One metric over a window: what was measured, and a line only when it was earned.

    ``days_with_data`` and ``days_needed`` are both sent so the interface can say how far short a
    window falls instead of silently drawing nothing.

    The shape is shared because the restraint is: body weight and resting pulse are different
    measurements that answer the same question the same way, and a second copy of these fields
    would be a second place for the minimum sample size to drift.
    """

    metric: str
    unit: str
    better: Literal["higher", "lower"] | None = None
    window_days: int
    days_with_data: int
    days_needed: int
    points: list[TrendPoint] = Field(default_factory=list)
    trend: TrendFit | None = None


class RecoveryTrend(MetricTrend):
    """A recovery metric's trend. Named apart from :class:`MetricTrend` so the API documents it."""


class WeightTrend(MetricTrend):
    """Body weight over a window.

    ``better`` is always ``None`` here. The same half-kilogram is a win to one person and a loss
    to another, and this application does not decide which.
    """


class WeightOther(BaseModel):
    """A figure a day holds that did not win, so choosing one hides nothing."""

    source: Literal["garmin", "manual", "fit"]
    kg: float


class WeightEntry(BaseModel):
    """One day of the body-weight log, after the day's sources have been settled.

    The winning row is sent whole. ``body_fat_pct`` is this row's own figure or nothing -- never
    another source's, which would describe a measurement nobody made.
    """

    day: date
    kg: float
    body_fat_pct: float | None = None
    muscle_mass_kg: float | None = None
    body_water_pct: float | None = None
    bmi: float | None = None
    source: Literal["garmin", "manual", "fit"]
    editable: bool
    others: list[WeightOther] = Field(default_factory=list)


BalanceGap = Literal["not_logged", "no_expenditure", "day_not_over"]


class BalanceDay(BaseModel):
    """One day of energy eaten against energy burned, in kilocalories.

    ``intake_kcal`` is ``None`` on a day with no diary entry -- not logged, which is not the same
    as nothing eaten. ``expenditure_kcal`` is Garmin's own figure for the day, ``None`` where none
    was stored. ``balance_kcal`` is eaten minus burned, so a deficit is negative, and it exists
    only when ``gaps`` is empty. ``intake_estimated_kcal`` is how much of the energy eaten was a
    guess, reported beside it rather than taken out of it.
    """

    day: date
    intake_kcal: float | None = None
    intake_estimated_kcal: float | None = None
    entries: int
    unconfirmed: int
    expenditure_kcal: int | None = None
    active_kcal: int | None = None
    bmr_kcal: int | None = None
    balance_kcal: float | None = None
    gaps: list[BalanceGap] = Field(default_factory=list)


class BalanceSummary(BaseModel):
    """The range over the days that have a balance, and a count of the days that do not.

    Every energy figure covers ``counted_days`` days and no others, and is ``None`` when that is
    zero. ``gap_days`` counts each reason on its own, so one day can count under two.
    """

    days: int
    counted_days: int
    total_balance_kcal: float | None = None
    mean_balance_kcal: float | None = None
    intake_kcal: float | None = None
    intake_estimated_kcal: float | None = None
    expenditure_kcal: int | None = None
    unconfirmed: int
    gap_days: dict[BalanceGap, int]


class BalanceResponse(BaseModel):
    """Answer of ``GET /api/balance``: each day of the range, oldest first, and its summary."""

    today: date
    first_day: date
    last_day: date
    days: list[BalanceDay] = Field(default_factory=list)
    summary: BalanceSummary


class WeightResponse(BaseModel):
    """Answer of ``GET /api/weight``: the log, the trend and the athlete's today.

    ``today`` is sent because the browser must not decide it. Its clock is the computer's, which
    is a different date from the athlete's for anyone whose machine sits in another zone, and the
    screen needs the day *before* it writes anything: it defaults the entry to today and refuses
    to step past it.
    """

    today: date
    window_days: int
    entries: list[WeightEntry] = Field(default_factory=list)
    trend: WeightTrend


class WeightWrite(BaseModel):
    """A figure the athlete typed. Kilograms, always: the unit system is a display setting."""

    day: date
    kg: float
    body_fat_pct: float | None = None


class Fast(BaseModel):
    """One fast: the span it covered, in UTC, and the goal it was held against.

    ``ended_at`` and ``duration_s`` are ``null`` while it runs; the screen counts from
    ``started_at``. ``goal_hours`` is ``null`` for a fast with no goal.
    """

    fast_id: int
    started_at: datetime
    ended_at: datetime | None = None
    goal_hours: float | None = None
    note: str | None = None
    duration_s: float | None = None


class FastLog(BaseModel):
    """Answer of ``GET /api/fasts``: the running fast, and one page of the ended ones."""

    running: Fast | None = None
    ended: list[Fast]
    ended_total: int
    limit: int
    offset: int
    has_fasted: bool
    last_goal_hours: float | None = None


class FastStart(BaseModel):
    """Start a fast. Every time carries an offset; one without is refused."""

    started_at: datetime | None = None
    goal_hours: float | None = None
    note: str | None = None


class FastEnd(BaseModel):
    """End the running fast, now or at an earlier time."""

    ended_at: datetime | None = None


class FastChange(BaseModel):
    """Correct a fast. A field left out is kept; ``goal_hours`` and ``note`` may be ``null``."""

    started_at: datetime | None = None
    ended_at: datetime | None = None
    goal_hours: float | None = None
    note: str | None = None


class RecoveryResponse(BaseModel):
    """Answer of ``GET /api/recovery``: the newest day of each stream, and every trend."""

    sleep: SleepDay | None = None
    hrv: HrvDay | None = None
    daily: DailySummary | None = None
    window_days: int
    trends: list[RecoveryTrend] = Field(default_factory=list)


# -- nutrition -------------------------------------------------------------


class FoodItem(BaseModel):
    """A product, with everything per 100 g, as the label states it."""

    food_item_id: int
    ean: str | None = None
    name: str
    brand: str | None = None
    kcal_100g: float
    protein_100g: float
    carbs_100g: float
    fat_100g: float
    sugars_100g: float | None = None
    saturated_fat_100g: float | None = None
    fiber_100g: float | None = None
    salt_100g: float | None = None
    serving_g: float | None = None
    source: str


class UsedFoodItem(FoodItem):
    """A product the diary has actually used, with how often and how recently."""

    uses: int
    last_day: date


class DiaryEntry(BaseModel):
    """One line of the diary.

    The figures are the ones stored when the entry was written, not a fresh computation: a
    product corrected next month must not rewrite what was eaten today.
    """

    food_log_id: int
    meal_slot_id: int
    food_item_id: int | None = None
    recipe_id: int | None = None
    name: str
    grams: float
    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    estimated: bool
    estimate_basis: str | None = None
    confirmed: bool


class DiaryTotals(BaseModel):
    """What a slot or a day adds up to.

    ``estimated_kcal`` is the part of ``kcal`` that nobody measured, and ``unconfirmed`` counts
    the entries still waiting to be accepted or corrected. Both are reported separately because
    a total that silently mixes a measurement with a guess has lost the only distinction this
    application insists on.
    """

    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    estimated_kcal: float
    unconfirmed: int


class DiarySlot(BaseModel):
    """One meal of the day, with its own entries and its own totals."""

    meal_slot_id: int
    name: str
    position: int
    entries: list[DiaryEntry]
    totals: DiaryTotals


class NutritionTarget(BaseModel):
    """A daily goal. ``weekday`` is -1 for the default, else Monday 0 through Sunday 6."""

    weekday: int
    kcal: float
    protein_g: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None
    water_ml: int | None = None


class AppliedTarget(NutritionTarget):
    """The target in force on one day, and whether that day overrides the default."""

    is_override: bool


class WaterEntry(BaseModel):
    water_log_id: int
    ml: int
    logged_at: datetime


class DiaryDay(BaseModel):
    """Everything the Nutrition screen draws for one day, in one request."""

    day: date
    slots: list[DiarySlot]
    totals: DiaryTotals
    target: AppliedTarget | None = None
    water: list[WaterEntry]
    water_ml: int


class LogFoodRequest(BaseModel):
    day: date
    meal_slot_id: int
    food_item_id: int
    grams: float = Field(gt=0, le=10_000)


class ChangeEntryRequest(BaseModel):
    grams: float | None = Field(default=None, gt=0, le=10_000)
    confirmed: bool | None = None


class LogWaterRequest(BaseModel):
    day: date
    ml: int = Field(gt=0, le=5_000)


class CopyRequest(BaseModel):
    """Copy one meal, or a whole day, onto another date."""

    source: date
    target: date
    meal_slot_id: int | None = None


class CopyResult(BaseModel):
    copied: int


class CreateFoodRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    brand: str | None = Field(default=None, max_length=200)
    ean: str | None = Field(default=None, max_length=32)
    kcal_100g: float = Field(ge=0, le=1_000)
    protein_100g: float = Field(default=0, ge=0, le=100)
    carbs_100g: float = Field(default=0, ge=0, le=100)
    fat_100g: float = Field(default=0, ge=0, le=100)
    sugars_100g: float | None = Field(default=None, ge=0, le=100)
    saturated_fat_100g: float | None = Field(default=None, ge=0, le=100)
    fiber_100g: float | None = Field(default=None, ge=0, le=100)
    salt_100g: float | None = Field(default=None, ge=0, le=100)
    serving_g: float | None = Field(default=None, gt=0, le=10_000)


class OffLookupRequest(BaseModel):
    ean: str = Field(min_length=1, max_length=32)


class OffSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)


class OffLookup(BaseModel):
    """One product by barcode, and whether asking for it sent anything out of the house.

    ``from_cache`` is shown on screen rather than kept as an implementation detail: this is the
    one feature of the application that contacts anything, so "this came from your own database"
    is a fact the person is entitled to.
    """

    product: FoodItem
    from_cache: bool
    #: ``database`` when it was already one of the user's products, ``catalogue`` when it was
    #: copied from the imported Open Food Facts dump, ``service`` when it was fetched. Only the
    #: last sent anything out of the house, which is what ``from_cache`` has always said.
    origin: Literal["database", "catalogue", "service"]


class OffCandidate(BaseModel):
    """One search hit: a product that might be the one, never a product that was stored.

    ``kcal_100g`` comes from the search index, which answers 32-bit figures, so it is here to
    tell two products apart and not to be recorded anywhere. ``complete`` says whether the hit
    carries all four figures the diary needs; an incomplete one can still be chosen, and
    confirming it fetches the product itself.
    """

    ean: str
    name: str
    brand: str | None = None
    quantity: str | None = None
    kcal_100g: float | None = None
    complete: bool


class CataloguePath(BaseModel):
    """A dump on this computer, as typed or pasted: an absolute path, never an address.

    Surrounding quotes are allowed, because Windows' "Copy as path" adds them.
    """

    path: str = Field(max_length=4096)


class CatalogueDump(BaseModel):
    """A file that was checked and can be imported, read from its footer alone."""

    path: str
    rows: int
    size_bytes: int


class JobState(BaseModel):
    """One background job as it stands, exactly as the progress stream sends it.

    ``done`` and ``total`` count whatever the job counts -- rows of the file, for an import.
    ``code`` is set when it failed or was cancelled; ``result`` when it finished, and for an
    import it is the importer's own report: rows in the file, accepted, products, duplicates,
    replaced, refused by reason, and the catalogue's size afterwards.
    """

    kind: str
    state: Literal["running", "finished", "failed", "cancelled"]
    started_at: datetime
    finished_at: datetime | None = None
    done: int = 0
    total: int | None = None
    code: str | None = None
    result: dict[str, object] | None = None


class CatalogueStatus(BaseModel):
    """The imported catalogue: how many products, the newest import, and the import running now
    or the last one since the application started."""

    products: int
    imported_at: datetime | None = None
    job: JobState | None = None
    #: The file the last accepted import read, to save typing it again.
    last_file: str = ""
    #: ``.parquet`` files in the Downloads folder, newest first: offered, never read unasked.
    suggestions: list[str] = Field(default_factory=list)


class CatalogueCleared(BaseModel):
    removed: int


class GarminCredentials(BaseModel):
    """Sent once, handed to the library and to nothing else: never stored, logged or returned."""

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


class GarminSecondFactor(BaseModel):
    login: str = Field(min_length=1, max_length=64)
    code: str = Field(min_length=1, max_length=32)


class GarminSignIn(BaseModel):
    """``second_factor`` is true when Garmin wants a code; ``login`` is what it is sent with."""

    second_factor: bool
    login: str | None = None


class GarminStream(BaseModel):
    """One stream: the newest day stored for good, and when it last ran."""

    stream: Literal["activities", "daily_summary", "sleep", "hrv"]
    through: date | None = None
    last_run_at: datetime | None = None


class GarminStatus(BaseModel):
    """Whether the account is connected, how its last sync ended, and what runs now.

    ``state`` is how the account stands after its last run: ``never`` before the first, ``ok``,
    ``cancelled``, ``rate_limited`` (the schedule backs off), ``auth_rejected`` (it has stopped
    until the user signs in again) or ``unreachable``. ``next_due`` is when the schedule will run
    it next, ``None`` while it will not run at all.
    """

    connected: bool
    offline: bool
    waiting_for_code: bool
    state: Literal["never", "ok", "cancelled", "rate_limited", "auth_rejected", "unreachable"]
    code: str | None = None
    last_run_at: datetime | None = None
    next_due: datetime | None = None
    interval_hours: int
    backfill_days: int
    streams: list[GarminStream] = Field(default_factory=list)
    job: JobState | None = None


class RecipeIngredient(BaseModel):
    """One ingredient, with the product it names beside it."""

    position: int
    food_item_id: int
    grams: float
    name: str
    brand: str | None = None
    kcal_100g: float
    protein_100g: float
    carbs_100g: float
    fat_100g: float


class Recipe(BaseModel):
    """A recipe and what it holds, recomputed from its ingredients on every read.

    Every figure below is ``None`` for a recipe with no ingredients yet. That is not a figure of
    zero: nothing has been entered, and the screen says so rather than showing an empty dish as
    a dish containing nothing.

    ``ingredient_weight_g`` is what went in and ``total_weight_g`` what the cook weighed when it
    came out; ``weight_g`` is whichever of the two the per-100 g figures were divided by, which
    is the finished weight whenever it is known. All three are returned so a screen can show the
    difference instead of presenting one as the other.
    """

    recipe_id: int
    name: str
    portions: float
    note: str | None = None
    ingredients: list[RecipeIngredient]
    ingredient_weight_g: float | None = None
    total_weight_g: float | None = None
    weight_g: float | None = None
    portion_g: float | None = None
    kcal: float | None = None
    protein_g: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None
    kcal_100g: float | None = None
    protein_100g: float | None = None
    carbs_100g: float | None = None
    fat_100g: float | None = None


class RecipeIngredientWrite(BaseModel):
    """An ingredient as the cook enters it: a product and a weight."""

    food_item_id: int
    grams: float = Field(gt=0, le=10_000)


class CreateRecipeRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    portions: float = Field(default=1, gt=0, le=100)
    total_weight_g: float | None = Field(default=None, gt=0, le=100_000)
    note: str | None = Field(default=None, max_length=2_000)
    ingredients: list[RecipeIngredientWrite] = Field(default_factory=list, max_length=100)


class ChangeRecipeRequest(BaseModel):
    """Every field optional: ``None`` means "leave this as it is".

    ``clear_total_weight`` is how a finished weight is taken away again, since ``None`` is
    already spoken for.
    """

    name: str | None = Field(default=None, min_length=1, max_length=200)
    portions: float | None = Field(default=None, gt=0, le=100)
    total_weight_g: float | None = Field(default=None, gt=0, le=100_000)
    clear_total_weight: bool = False
    note: str | None = Field(default=None, max_length=2_000)
    ingredients: list[RecipeIngredientWrite] | None = Field(default=None, max_length=100)


class LogRecipeRequest(BaseModel):
    """Grams of the finished dish, not portions: the diary speaks in grams throughout."""

    day: date
    meal_slot_id: int
    recipe_id: int
    grams: float = Field(gt=0, le=10_000)


class SetTargetRequest(BaseModel):
    weekday: int = Field(ge=-1, le=6)
    kcal: float = Field(gt=0, le=20_000)
    protein_g: float | None = Field(default=None, ge=0, le=2_000)
    carbs_g: float | None = Field(default=None, ge=0, le=2_000)
    fat_g: float | None = Field(default=None, ge=0, le=2_000)
    water_ml: int | None = Field(default=None, gt=0, le=20_000)


class EstimateIn(BaseModel):
    """One guessed portion, in one of two forms, never both.

    A food named here with its four figures per 100 g; or one of the person's stored products,
    named by ``food_item_id`` alone, whose name and figures the server reads itself (ADR 0015).
    A row that names a product and also carries a name or a figure is refused, so a browser can
    never send figures in place of the product's. The diary checks the ranges, as it does for MCP.
    """

    food_item_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    grams: float
    kcal_100g: float | None = None
    protein_100g: float | None = None
    carbs_100g: float | None = None
    fat_100g: float | None = None
    basis: str = Field(min_length=3, max_length=500)

    @model_validator(mode="after")
    def _one_form(self) -> EstimateIn:
        own = (self.name, self.kcal_100g, self.protein_100g, self.carbs_100g, self.fat_100g)
        if self.food_item_id is not None:
            if any(value is not None for value in own):
                raise ValueError("a stored product brings its own name and figures")
        elif any(value is None for value in own):
            raise ValueError("a food that is no stored product needs a name and four figures")
        return self


class LogEstimatesRequest(BaseModel):
    """Several guessed portions for one meal, stored together or not at all."""

    day: date
    meal_slot_id: int
    estimates: list[EstimateIn] = Field(min_length=1, max_length=20)


# -- a photograph of a meal ------------------------------------------------------


class PhotoProblem(BaseModel):
    """Why one value of a proposed row cannot be saved as it stands, as two codes."""

    #: ``name``, ``grams``, ``kcal_100g``, ``protein_100g``, ``carbs_100g``, ``fat_100g`` or
    #: ``macros`` for the three together.
    field: str
    #: ``missing``, ``not_a_number``, ``out_of_range`` or ``too_long``.
    code: str


class PhotoRow(BaseModel):
    """One food a model proposed. A figure it left out or did not write as a number is null."""

    name: str
    grams: float | None
    kcal_100g: float | None
    protein_100g: float | None
    carbs_100g: float | None
    fat_100g: float | None
    problems: list[PhotoProblem]


class PhotoLimits(BaseModel):
    """The ranges a row must fall in before it can be saved: the diary's own, so the screen can
    mark a figure as the person types it rather than after a refused save."""

    name_max: int
    grams_max: float
    kcal_100g_max: float
    grams_100g_max: float


class PhotoProposal(BaseModel):
    """What a model proposed for one photograph. No row means it saw no food.

    Nothing here has been stored, and the photograph itself is kept nowhere.
    """

    model: str
    seconds: float
    rows: list[PhotoRow]
    limits: PhotoLimits


# -- the assistant -------------------------------------------------------------


class AssistantStatus(BaseModel):
    """Which backend and model the assistant would use, and the first thing missing, if any.

    Reads no secret: whether a Claude key is stored is asked separately, by the one screen that
    offers to store one, because reading the keyring can put an unlock prompt in front of the
    person and this is asked whenever the Assistant screen opens.
    """

    backend: str
    model: str
    #: The first reason a question could not be asked yet, as an error code, or ``None``.
    problem: str | None
    offline: bool
    prompt_version: str
    #: Whether a photograph of a meal can be read: a local model is chosen, nothing is missing,
    #: and its endpoint is on this computer. The diary offers the photograph only then.
    reads_photographs: bool = False


class AssistantPrompt(BaseModel):
    """The system prompt exactly as it would be sent today, for the read-only view in Settings."""

    version: str
    text: str


class ClaudeKeyState(BaseModel):
    """Whether a Claude API key is stored, and whether the keyring could be asked. Never the key."""

    state: str
    stored: bool


class ClaudeKeyRequest(BaseModel):
    #: Bounded and stripped of nothing: a key with a space in it is refused, not repaired.
    key: str = Field(min_length=1, max_length=400)


class ClaudeModel(BaseModel):
    id: str
    name: str = ""


class ClaudeModelsResponse(BaseModel):
    models: list[ClaudeModel]


class ChatRequest(BaseModel):
    """One question. Without ``conversation_id`` it starts a new conversation."""

    message: str = Field(max_length=20_000)
    conversation_id: str | None = Field(default=None, max_length=64)
    #: The interface's own language and units, which the browser may have chosen differently
    #: from the saved settings. The answer follows what the person is looking at.
    language: Literal["en", "pl"] | None = None
    units: Literal["metric", "imperial"] | None = None


class ChartMetricInfo(BaseModel):
    """One entry of the chart catalogue. Labels are the browser's: this is an identifier."""

    metric: str
    group: str
    unit: str
    period: str
    marks: str
    ranges: list[int]
    default_range: int
    by_sport: bool
    fit: bool


class ChartCatalogue(BaseModel):
    metrics: list[ChartMetricInfo]
    max_charts: int
    max_points: int


class ChartPoint(BaseModel):
    """One week or one day. ``value`` is ``None`` for a day the diary holds nothing for.

    ``day`` is the week's Monday for a weekly sum. ``complete`` is false for the week or the day
    that is still running, so its bar can be shown as unfinished rather than as a bad week.
    ``estimated_kcal`` is the guessed part of the energy eaten, kept apart from the measured part.
    """

    day: date
    value: float | None
    complete: bool
    gaps: list[str]
    estimated_kcal: float | None


class ChartSeries(BaseModel):
    """One chart. SI units with the unit named, as everywhere: the browser converts for display.

    ``fit`` is present only for a measured metric with at least ``days_needed`` measured days;
    a sum never carries one.
    """

    metric: str
    unit: str
    period: str
    marks: str
    range: int
    sport: str | None
    first_day: date
    last_day: date
    points: list[ChartPoint]
    fit: TrendFit | None
    days_with_data: int | None
    days_needed: int | None


class ChartSpec(BaseModel):
    """One chart of a layout as it is written: a metric, a range, and optionally a sport."""

    metric: str = Field(max_length=64)
    range: int
    sport: str | None = Field(default=None, max_length=64)


class StoredChart(ChartSpec):
    """One chart of a layout as it is read back. ``problem`` says why it cannot be drawn."""

    problem: str | None


class ChartLayoutWrite(BaseModel):
    name: str = Field(max_length=200)
    charts: list[ChartSpec] = Field(max_length=100)


class ChartLayout(BaseModel):
    """A saved layout. ``problem`` is set, and ``charts`` empty, when the row cannot be read."""

    chart_layout_id: int
    name: str
    charts: list[StoredChart]
    problem: str | None
    updated_at: datetime


class ChartLayoutList(BaseModel):
    layouts: list[ChartLayout]


class AssistantTest(BaseModel):
    """How the chosen model answered one trivial question, and how long that took."""

    backend: str
    model: str
    elapsed_ms: int
    #: The first characters of what it said, so the person sees it really was the model.
    reply: str


class ChatStep(BaseModel):
    """One tool the model called, shown beside the answer so the person can see what it read."""

    tool: str
    arguments: object
    ok: bool
    error: str | None = None


class ChatResponse(BaseModel):
    conversation_id: str
    #: Plain text. The screen shows it as text and never as markup.
    reply: str
    steps: list[ChatStep]
    #: ``done``; ``truncated`` when the answer was cut at its length limit; ``refused`` when the
    #: model declined; ``too_many_steps`` when it kept calling tools past the bound.
    stop: Literal["done", "truncated", "refused", "too_many_steps"]
    backend: str
    model: str
