/**
 * The only place that talks to the backend.
 *
 * The backend returns error codes, never sentences, so a failure here carries a
 * code the caller turns into a message from the i18n files.
 */

export class ApiError extends Error {
  constructor(
    readonly code: string,
    readonly status: number,
  ) {
    super(code)
    this.name = 'ApiError'
  }
}

/**
 * A request whose answer is "it worked" and nothing else.
 *
 * `request` cannot be used for a 204: there is no body to parse and `response.json()` throws on
 * an empty one. Written out rather than left as a bare `fetch`, because a bare `fetch` treats a
 * 404 and a 500 as success -- deleting an entry that is not there would have reported nothing.
 */
async function requestNoContent(path: string, init: RequestInit): Promise<void> {
  let response: Response
  try {
    response = await fetch(path, init)
  } catch {
    throw new ApiError('unreachable', 0)
  }
  if (!response.ok) {
    let code = 'request_failed'
    try {
      const body = (await response.json()) as { code?: string; detail?: string }
      code = body.code ?? body.detail ?? code
    } catch {
      // A non-JSON body means the server did not get far enough to make one.
    }
    throw new ApiError(code, response.status)
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, init)
  } catch {
    throw new ApiError('unreachable', 0)
  }
  if (!response.ok) {
    let code = 'request_failed'
    try {
      const body = (await response.json()) as { code?: string; detail?: string }
      code = body.code ?? body.detail ?? code
    } catch {
      // A non-JSON body means the server did not get far enough to make one.
    }
    throw new ApiError(code, response.status)
  }
  return (await response.json()) as T
}

export interface ActivitySummary {
  activity_id: string
  sport: string
  sub_sport: string | null
  name: string | null
  start_time: string
  local_date: string
  duration_s: number | null
  moving_duration_s: number | null
  distance_m: number | null
  elevation_gain_m: number | null
  avg_hr_bpm: number | null
  max_hr_bpm: number | null
  avg_speed_mps: number | null
  max_speed_mps: number | null
  kcal: number | null
  has_records: boolean
  /** The type that counts: the athlete's when they set one. `null` for a sport without types. */
  session_type: string | null
  session_type_overridden: boolean
}

/**
 * A session's type and why: the rules' answer, the athlete's own beside it, and the figures and
 * levels the rules compared. Units are in the key names, as everywhere.
 */
export interface SessionTypeAnswer {
  activity_id: string
  sport: string
  local_date: string
  name: string | null
  session_type: string | null
  rules_type: string | null
  override_type: string | null
  rule: string | null
  features: Record<string, number | string | boolean | null>
  thresholds: Record<string, number | null>
  window_first_day: string | null
  window_last_day: string | null
  window_sessions: number | null
  classifier_version: number | null
  window_days: number
  min_sessions: number
}

export interface ActivityPage {
  total: number
  limit: number
  offset: number
  items: ActivitySummary[]
}

export interface ActivityLap {
  lap_index: number
  start_time: string | null
  duration_s: number | null
  distance_m: number | null
  avg_hr_bpm: number | null
  max_hr_bpm: number | null
  avg_speed_mps: number | null
  avg_power_w: number | null
  avg_cadence_rpm: number | null
  elevation_gain_m: number | null
  kcal: number | null
}

export interface HeartRateZone {
  zone_index: number
  lower_bpm: number | null
  upper_bpm: number | null
  duration_s: number | null
}

export interface ActivitySeries {
  elapsed_s: number[]
  hr_bpm: (number | null)[] | null
  speed_mps: (number | null)[] | null
  altitude_m: (number | null)[] | null
  distance_m: (number | null)[] | null
  cadence_rpm: (number | null)[] | null
  power_w: (number | null)[] | null
  sampled_from: number
  /** The last record's time: each drawn x is its bucket's first, so the last one stops short. */
  last_elapsed_s: number | null
}

export interface ActivityDetail {
  activity: ActivitySummary
  laps: ActivityLap[]
  hr_zones: HeartRateZone[]
  series: ActivitySeries
  has_route: boolean
  session_type: SessionTypeAnswer | null
  /** A gym session's sets, or `null` when the activity has none stored. */
  strength: StrengthSets | null
  /** A pool swim's lengths, or `null` when the activity has none stored. */
  pool: PoolLengths | null
}

/**
 * Why a set or a length looks impossible, with the figure and what it was held to: `limit` for a
 * set, `median` and `ratio` for a length.
 */
export interface RecordingFlag {
  code: string
  value: number
  limit: number | null
  median: number | null
  ratio: number | null
}

export interface StrengthSet {
  set_index: number
  set_type: string
  start_time: string | null
  duration_s: number | null
  repetitions: number | null
  /** The file's load, only ever positive; `null` when the watch recorded none. */
  weight_kg: number | null
  /** The watch's `category` array as it wrote it. It does not identify the exercise. */
  watch_category: (string | null)[] | null
  /** The athlete's own name for the exercise. */
  exercise_label: string | null
  /** The athlete's own load, which wins over the file's. */
  load_kg: number | null
  excluded: boolean
  edited_at: string | null
  /** The watch's distinct guesses, `unknown` left out: words to show as a guess, never as fact. */
  watch_suggestion: string[]
  effective_load_kg: number | null
  load_source: 'athlete' | 'watch' | null
  flags: RecordingFlag[]
}

export interface StrengthSummary {
  sets: number
  active_sets: number
  repetitions: number
  time_under_load_s: number
  rest_s: number
  work_to_rest_ratio: number | null
  total_reps_reported: number | null
  /** Load times reps over the sets that carry a load; `null`, never zero, when none does. */
  volume_kg: number | null
  loaded_sets: number
  unloaded_sets: number
  flagged_sets: number
  excluded_sets: number
}

export interface StrengthSets {
  activity_id: string
  sport: string
  sub_sport: string | null
  sets: StrengthSet[]
  summary: StrengthSummary
}

export interface PoolLength {
  length_index: number
  length_type: string
  start_time: string | null
  duration_s: number | null
  strokes: number | null
  swim_stroke: string | null
  cadence_spm: number | null
  swolf: number | null
  excluded: boolean
  edited_at: string | null
  /** The pool length over the length's seconds; `null` for a rest. */
  speed_mps: number | null
  flags: RecordingFlag[]
}

/** Figures over a set of active lengths. Distance is lengths counted times the pool length. */
export interface SwimFigures {
  lengths: number
  duration_s: number
  strokes: number
  avg_strokes: number | null
  avg_swolf: number | null
  distance_m: number | null
  speed_mps: number | null
}

export interface PoolSummary extends SwimFigures {
  idle_lengths: number
  rest_s: number
  length_messages: number
  num_lengths_reported: number | null
  flagged_lengths: number
  excluded_lengths: number
}

export interface PoolLengths {
  activity_id: string
  sport: string
  sub_sport: string | null
  /** Metres, whatever the pool was built in: a 25-yard pool is 22.86. */
  pool_length_m: number | null
  /** What the file says the pool was built in: `metric` or `statute`. */
  pool_length_unit: string | null
  lengths: PoolLength[]
  summary: PoolSummary
  by_stroke: (SwimFigures & { swim_stroke: string })[]
}

export interface SportCount {
  sport: string
  activities: number
  distance_m: number
  duration_s: number
}

/**
 * Stop the application. The server answers first and stops afterwards, so a resolved promise
 * means the stop has been scheduled; every request after it fails as unreachable.
 */
export function quitApplication() {
  return request<{ quitting: boolean }>('/api/quit', { method: 'POST' })
}

/** Show the backups or the exports folder in the system's file manager. By name, never by path. */
export function openFolder(which: 'backups' | 'exports') {
  return request<{ path: string }>(`/api/folders/${which}/open`, { method: 'POST' })
}

export function listActivities(options: { limit?: number; offset?: number; sport?: string } = {}) {
  const query = new URLSearchParams()
  if (options.limit !== undefined) query.set('limit', String(options.limit))
  if (options.offset !== undefined) query.set('offset', String(options.offset))
  if (options.sport) query.set('sport', options.sport)
  const suffix = query.toString()
  return request<ActivityPage>(`/api/activities${suffix ? `?${suffix}` : ''}`)
}

export function listSports() {
  return request<SportCount[]>('/api/activities/sports')
}

export function getActivity(activityId: string) {
  return request<ActivityDetail>(`/api/activities/${encodeURIComponent(activityId)}`)
}

/**
 * What a stretch of an activity was, computed by the server over its stored records -- never
 * over the points a chart drew, which for a long activity are bucket means. `start_s` and `end_s`
 * are the records the stretch snapped to; fewer than two records is no stretch, and then every
 * figure that needs an interval is null.
 */
export interface RangeSummary {
  activity_id: string
  requested_start_s: number
  requested_end_s: number
  start_s: number | null
  end_s: number | null
  record_count: number
  elapsed_s: number | null
  moving_s: number | null
  distance_m: number | null
  moving_distance_m: number | null
  avg_speed_mps: number | null
  avg_hr_bpm: number | null
  avg_cadence_rpm: number | null
  avg_power_w: number | null
  avg_temperature_c: number | null
  start_altitude_m: number | null
  end_altitude_m: number | null
  elevation_gain_m: number | null
  elevation_loss_m: number | null
  hr_zones: HeartRateZone[]
  lap_indexes: number[]
}

export function getActivityRange(
  activityId: string,
  startS: number,
  endS: number,
  signal?: AbortSignal,
) {
  const query = new URLSearchParams({ start_s: String(startS), end_s: String(endS) })
  return request<RangeSummary>(
    `/api/activities/${encodeURIComponent(activityId)}/range?${query}`,
    { signal },
  )
}

/**
 * An activity's positions, with every point within the privacy radius of either end already
 * taken out by the server. A new line starts wherever `segment` changes.
 */
export type RouteAnswer = {
  activity_id: string
  privacy_radius_m: number
  positioned_records: number
  hidden_records: number
  sampled_from: number
  segments: number
  bounds: { south_deg: number; west_deg: number; north_deg: number; east_deg: number } | null
  track: {
    latitude_deg: number[]
    longitude_deg: number[]
    elapsed_s: number[]
    altitude_m: (number | null)[]
    distance_m: (number | null)[]
    /**
     * Moving time and climb from the start of the activity to each point, counted on the server
     * over every record, the hidden ones included, and scaled to finish on the activity's own
     * figures. What a video's counters show at that point; the page never adds anything up.
     */
    moving_s: (number | null)[]
    ascent_m: (number | null)[]
    segment: number[]
  }
  /** The activity's own distance, moving time and climb: what the counters finish on. */
  totals: {
    distance_m: number | null
    moving_s: number | null
    ascent_m: number | null
    avg_speed_mps: number | null
  }
}

export function getRoute(activityId: string) {
  return request<RouteAnswer>(`/api/activities/${encodeURIComponent(activityId)}/route`)
}

export type RouteExportSize = 'portrait' | 'square' | 'landscape'

/** Where a route video or image landed. */
export type RouteExportAnswer = {
  filename: string
  directory: string
  kind: 'mp4' | 'webm' | 'png'
  bytes: number
}

/**
 * Hand the finished file to the server, which writes it into the exports folder and says where.
 * The server checks the first bytes and renders nothing; the page has already drawn every frame.
 */
export function saveRouteExport(activityId: string, size: RouteExportSize, file: Blob) {
  const id = encodeURIComponent(activityId)
  return request<RouteExportAnswer>(`/api/activities/${id}/route-export?size=${size}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream' },
    body: file,
  })
}

/** Set the athlete's own type for a session, or go back to the rules' answer with `null`. */
export function setSessionType(activityId: string, sessionType: string | null) {
  return request<SessionTypeAnswer>(`/api/activities/${encodeURIComponent(activityId)}/session-type`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_type: sessionType }),
  })
}

/**
 * The athlete's answers for one set: all three together, because the server replaces all three.
 * `load_kg` is kilograms whatever the display unit; `null` clears it.
 */
export function editSet(
  activityId: string,
  setIndex: number,
  change: { exercise_label: string | null; load_kg: number | null; excluded: boolean },
) {
  return request<StrengthSets>(
    `/api/activities/${encodeURIComponent(activityId)}/sets/${setIndex}`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(change),
    },
  )
}

/** Leave a length out of every figure, or count it again. */
export function editLength(activityId: string, lengthIndex: number, excluded: boolean) {
  return request<PoolLengths>(
    `/api/activities/${encodeURIComponent(activityId)}/lengths/${lengthIndex}`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ excluded }),
    },
  )
}

export type ProgressMetric =
  | 'efficiency'
  | 'decoupling'
  | 'block_efficiency'
  | 'work_rate'
  | 'hr_recovery'
  | 'race_time'

export type ProgressUnit = 'm_per_beat' | 'w_per_bpm' | 'pct' | 'mps' | 'w' | 'bpm' | 's'

export interface ProgressPoint {
  activity_id: string
  local_date: string
  name: string | null
  overridden: boolean
  value: number
  figures: Record<string, number | null>
  confounders: {
    elevation_gain_per_km_m: number | null
    indoor: boolean
    /** Moving speed over the samples the grade adjustment used; null where none applies. */
    speed_mps: number | null
    /** What the same effort would have covered on level ground (Minetti et al. 2002). */
    grade_adjusted_speed_mps: number | null
  }
}

export interface ProgressSeries {
  /** What every session in the series shares: the measure, indoors or out, the rep or race. */
  held_constant: {
    measure?: 'speed' | 'power' | 'heart_rate'
    indoor: boolean
    rep_m?: number
    rep_s?: number
    distance_m?: number
  }
  unit: ProgressUnit
  points: ProgressPoint[]
  sessions: number
  first_day: string
  last_day: string
  trend: TrendFit | null
  withheld: 'too_few_sessions' | 'water_moves_the_boat' | null
}

export interface ProgressExcluded {
  activity_id: string
  local_date: string
  name: string | null
  overridden: boolean
  reason: string
}

export interface ProgressAnswer {
  sport: string
  session_type: string
  metric: ProgressMetric
  metrics: ProgressMetric[]
  better: 'higher' | 'lower'
  first_day: string | null
  last_day: string | null
  min_sessions: number
  series: ProgressSeries[]
  excluded: ProgressExcluded[]
}

export interface ProgressCatalogue {
  sports: { sport: string; counts: Record<string, number> }[]
  metrics: Record<string, ProgressMetric[]>
  better: Record<ProgressMetric, 'higher' | 'lower'>
  min_sessions: number
}

export function getProgressCatalogue() {
  return request<ProgressCatalogue>('/api/progress/catalogue')
}

export function getProgress(query: {
  sport: string
  session_type: string
  metric?: ProgressMetric
}) {
  const params = new URLSearchParams({ sport: query.sport, session_type: query.session_type })
  if (query.metric) params.set('metric', query.metric)
  return request<ProgressAnswer>(`/api/progress?${params.toString()}`)
}

export interface ExportTable {
  table: string
  rows: number
  filename: string | null
}

export interface ExportTableList {
  tables: ExportTable[]
  directory: string
  total_rows: number
}

export interface ExportResult {
  filename: string
  directory: string
  format: 'csv' | 'json'
  schema_version: number
  created_at: string
  total_rows: number
  tables: ExportTable[]
}

export function listExportTables() {
  return request<ExportTableList>('/api/export')
}

/**
 * Write one plain archive.
 *
 * `acknowledged` is not a formality and is not defaulted here: the backend refuses without it,
 * because the file is unencrypted and holds every GPS position in the database. A caller passes
 * it only after the consequence has been put in front of the user.
 */
export function writeExport(options: {
  format: 'csv' | 'json'
  tables?: string[]
  acknowledged: boolean
}) {
  return request<ExportResult>('/api/export', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      format: options.format,
      tables: options.tables ?? [],
      acknowledged: options.acknowledged,
    }),
  })
}

/* ------------------------------------------------------------------ */
/* Backup and restore.                                                  */

export interface BackupFile {
  filename: string
  size_bytes: number
  created_at: string
  encrypted: boolean
  /** Which folder it is in, set only when that is not the backup folder on screen. */
  directory: string | null
}

export interface BackupFolder {
  directory: string
  files: BackupFile[]
  newest: string | null
  /** This build's own schema version, for comparing against a backup's. */
  schema_version: number
  /** The sync service this folder looks like it belongs to, or null for an ordinary folder. */
  synchronised_by: string | null
  /** Why the application thinks so, phrased so the user can check it. */
  synchronised_because: string | null
}

export interface BackupWritten {
  filename: string
  directory: string
  size_bytes: number
  encrypted: boolean
  schema_version: number
  created_at: string
  total_rows: number
  tables: Record<string, number>
}

export interface BackupSummary {
  filename: string
  encrypted: boolean
  app_version: string
  schema_version: number
  created_at: string
  total_rows: number
  tables: Record<string, number>
  verified: boolean
}

export interface RestoreResult {
  total_rows: number
  tables: Record<string, number>
  schema_version_restored: number
  schema_version_now: number
  safety_backup: string | null
  /** Where the copy went, set only when that is not the backup folder on screen. */
  safety_backup_directory: string | null
}

export function listBackups() {
  return request<BackupFolder>('/api/backup')
}

/**
 * Write one backup.
 *
 * Two paths, and the difference is not cosmetic. With a password the file is encrypted and needs
 * no acknowledgement. Without one it is a readable copy of everything, GPS positions included,
 * so `acknowledged` is required and is passed only once the consequence has been put in front of
 * the user — exactly as `writeExport` does.
 */
export function writeBackup(options: { password?: string; acknowledged: boolean }) {
  return request<BackupWritten>('/api/backup', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      password: options.password ?? '',
      acknowledged: options.acknowledged,
    }),
  })
}

/** Verify one backup and read what it holds. The summary shown before a restore is confirmed. */
export function inspectBackup(options: {
  filename: string
  password?: string
  /** Which folder the row came from, when the same name is in both. See `listBackups`. */
  elsewhere?: boolean
}) {
  return request<BackupSummary>('/api/backup/inspect', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      filename: options.filename,
      password: options.password ?? '',
      elsewhere: options.elsewhere ?? false,
    }),
  })
}

/**
 * Replace every row in the database with one backup's contents.
 *
 * `acknowledged` is required whatever the file: in a single-user application the rows this
 * replaces exist nowhere else.
 */
export function restoreBackup(options: {
  filename: string
  password?: string
  acknowledged: boolean
  /** As on `inspectBackup`: the file confirmed in the dialog has to be the file restored. */
  elsewhere?: boolean
}) {
  return request<RestoreResult>('/api/backup/restore', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      filename: options.filename,
      password: options.password ?? '',
      acknowledged: options.acknowledged,
      elsewhere: options.elsewhere ?? false,
    }),
  })
}

/**
 * Put a backup from elsewhere into the backup folder. Nothing is restored.
 *
 * **Use the returned `filename`, never the one that was picked.** The server never replaces a
 * file already in the folder, so an upload of a name that is taken lands under a different one;
 * inspecting the picked name would describe the older file instead.
 */
export async function uploadBackup(file: File) {
  const body = new FormData()
  body.append('file', file, file.name)
  return request<BackupFile>('/api/backup/upload', { method: 'POST', body })
}

/* ------------------------------------------------------------------ */
/* Uploading activity files, and the history of what that did.          */

export interface ImportedFile {
  filename: string
  result: 'imported' | 'duplicate' | 'unsupported' | 'error'
  detail: string | null
  activity_id: string | null
}

export interface ImportReport {
  files: ImportedFile[]
  imported: number
  duplicates: number
  unsupported: number
  errors: number
}

export interface ImportLogEntry extends ImportedFile {
  import_log_id: number
  kind: string
  finished_at: string | null
}

export interface ImportHistory {
  entries: ImportLogEntry[]
  total: number
  imported: number
  duplicates: number
  unsupported: number
  errors: number
}

/**
 * Upload FIT files or ZIP archives and learn what happened to each one.
 *
 * Several files in one request, because the per-file answer is the point: a batch where one
 * file is a duplicate and another is not a FIT file at all must report both, and a request per
 * file would report a batch as a row of unrelated successes and failures.
 */
export async function importActivities(files: File[]) {
  const body = new FormData()
  for (const file of files) body.append('files', file, file.name)
  return request<ImportReport>('/api/activities/import', { method: 'POST', body })
}

export interface WatchFolders {
  suggestions: string[]
  last_used: string
}

/**
 * Folders that hold `GARMIN/Activity`, and the one imported from last time.
 *
 * An empty `suggestions` is an ordinary answer. It means nothing was found where the application
 * looks, never that no watch is connected: a watch held by a desktop file manager is invisible
 * to the server, so the interface must not translate this into "no watch".
 */
export function watchFolders() {
  return request<WatchFolders>('/api/activities/watch')
}

/**
 * Import every activity file in a mounted watch folder.
 *
 * The same importer and the same deduplication as a drag-and-drop, so importing the same folder
 * twice reports duplicates and changes nothing. Nothing is ever written to the watch.
 */
export function importFromWatch(folder: string) {
  return request<ImportReport>('/api/activities/watch', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ folder }),
  })
}

/** What has been imported, newest first. The counts are over the whole log, not the page. */
export function importHistory(limit = 50) {
  return request<ImportHistory>(`/api/activities/imports?limit=${limit}`)
}

/* ------------------------------------------------------------------ */
/* The backup schedule, and the password it needs to run unattended.    */

/**
 * What the schedule is doing.
 *
 * `code` is only meaningful for a state that is actually blocked. Measured against the running
 * application: while a backup is being written the state is `running` and `code` is still the
 * code of the problem that was just fixed, so a screen that shows the code whenever it is there
 * reports "needs a password" over an encrypted backup in progress. `scheduleProblem` below is
 * the one place that decides.
 */
export interface ScheduleStatus {
  state: 'off' | 'waiting' | 'running' | 'needs_password' | 'holding' | 'failed'
  schedule: string
  next_due: string | null
  last_run: string | null
  code: string | null
  runs: number
}

/** The states in which `code` says something true. See `ScheduleStatus.code`. */
const BLOCKED: ReadonlySet<string> = new Set(['needs_password', 'holding', 'failed'])

/** The schedule's problem, or `null` when it does not have one right now. */
export function scheduleProblem(status: ScheduleStatus | null): string | null {
  if (!status || !BLOCKED.has(status.state)) return null
  return status.code
}

/**
 * Whether the schedule is in a state that stops it running.
 *
 * Separate from `scheduleProblem`, which can be `null` for a blocked schedule: `failed` carries
 * its reason in a `detail` the API strips, so a screen that decided "is this bad" from the code
 * alone painted a failed schedule as healthy.
 */
export function scheduleBlocked(status: ScheduleStatus | null): boolean {
  return status !== null && BLOCKED.has(status.state)
}

export interface Meta {
  version: string
  schema_version: number
  language: string
  units: string
  offline: boolean
  timezone: string
  mcp_endpoint: string
  documents_dir: string
  backup_dir: string
  data_dir: string
  schedule: ScheduleStatus | null
}

export function getMeta() {
  return request<Meta>('/api/meta')
}

export interface Settings {
  language: string
  units: string
  offline: boolean
  timezone: string
  /** Hours between two scheduled Garmin syncs. */
  sync_interval_hours: number
  /** How far back the first Garmin sync goes. */
  backfill_days: number
  backup_schedule: string
  backup_dir: string
  backup_keep: number
  backup_encrypt_local: boolean
  /** Metres around the first and last position of every route; 0 is off. */
  privacy_radius_m: number
  llm_backend: string
  llm_base_url: string
  llm_model: string
  /** Claude's model, kept apart from the local one so choosing either never erases the other. */
  claude_model: string
  /** Appended after the assistant's fixed rules, which it cannot replace. */
  llm_extra_instructions: string
}

/**
 * One model an endpoint offers.
 *
 * Only `id` is ever there: one of the two runtimes this project measured returned
 * `{id, object, created, owned_by}` and nothing else. `loaded` is three-valued on purpose --
 * `null` is an endpoint that did not say, which is not the same as one that said no.
 */
export interface DiscoveredModel {
  id: string
  name: string
  description: string
  loaded: boolean | null
}

export interface ModelList {
  endpoint: string
  models: DiscoveredModel[]
  measured: boolean
}

/**
 * Ask a model endpoint what it serves.
 *
 * The address is sent rather than read from the settings, because the button is pressed on a
 * field the user is still typing in. A `POST` although it reads: it reaches out to something
 * outside the application and is pressed deliberately, and a `GET` would invite a client to ask
 * on every page load.
 */
export function discoverModels(baseUrl: string) {
  return request<ModelList>('/api/llm/models', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ base_url: baseUrl }),
  })
}

export function getSettings() {
  return request<Settings>('/api/settings')
}

/**
 * Change settings. Only the fields given are sent, because that is what the endpoint expects.
 *
 * Changing `backup_schedule` is what makes the schedule exist at all, and the endpoint wakes it,
 * so nothing here has to.
 */
export function saveSettings(changed: Partial<Settings>) {
  return request<Settings>('/api/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(changed),
  })
}

/**
 * Whether a password is stored for the schedule, and whether the keyring could be asked at all.
 *
 * `state` is `ready`, `locked` or `unavailable` -- three answers on purpose, because "unlock
 * your keyring", "this computer has no keyring" and "you have not set one" send the user to
 * three different places.
 */
export interface BackupPasswordState {
  state: 'ready' | 'locked' | 'unavailable'
  stored: boolean
}

export function getBackupPassword() {
  return request<BackupPasswordState>('/api/backup/password')
}

/**
 * Store the password the schedule will use, with the consent that storing it requires.
 *
 * `consent` is a required argument and is never defaulted here. The server refuses without it,
 * and the point of that refusal is that somebody was shown what they were agreeing to; a client
 * that filled it in would turn the safeguard into a formality.
 */
export function setBackupPassword(options: { password: string; consent: boolean }) {
  return request<BackupPasswordState>('/api/backup/password', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ password: options.password, consent: options.consent }),
  })
}

/** Take the stored password back out. The consent is withdrawn with it. */
export function forgetBackupPassword() {
  return request<BackupPasswordState>('/api/backup/password', { method: 'DELETE' })
}

/* ------------------------------------------------------------------ */
/* The assistant                                                       */
/* ------------------------------------------------------------------ */

/** What the assistant would use, and the first thing missing. Reads no secret. */
export interface AssistantStatus {
  backend: 'none' | 'openai_compatible' | 'claude' | string
  model: string
  problem: string | null
  offline: boolean
  prompt_version: string
  /** A local model on this computer is chosen, so a photograph of a meal can be read. */
  reads_photographs: boolean
}

/** One tool the model called while answering, shown so the person can see what it read. */
export interface AssistantStep {
  tool: string
  arguments: unknown
  ok: boolean
  error: string | null
}

export interface AssistantAnswer {
  conversation_id: string
  /** Plain text, shown as text and never as markup. */
  reply: string
  steps: AssistantStep[]
  stop: 'done' | 'truncated' | 'refused' | 'too_many_steps'
  backend: string
  model: string
}

export interface ClaudeKeyState {
  state: string
  stored: boolean
}

export interface ClaudeModel {
  id: string
  name: string
}

/** How the chosen model answered one trivial question, and how long it took. */
export interface AssistantTest {
  backend: string
  model: string
  elapsed_ms: number
  reply: string
}

/** Ask the chosen model one trivial question, with no tools and none of the person's data. */
export function testAssistant() {
  return request<AssistantTest>('/api/assistant/test', { method: 'POST' })
}

export function getAssistantStatus() {
  return request<AssistantStatus>('/api/assistant/status')
}

/** The system prompt exactly as it would be sent, in the language and units on screen. */
export function getAssistantPrompt(language: string, units: string) {
  const query = new URLSearchParams({ language, units })
  return request<{ version: string; text: string }>(`/api/assistant/prompt?${query}`)
}

export function askAssistant(question: {
  message: string
  conversation_id?: string
  language: string
  units: string
}) {
  return request<AssistantAnswer>('/api/assistant/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(question),
  })
}

export function getClaudeKey() {
  return request<ClaudeKeyState>('/api/assistant/claude-key')
}

export function setClaudeKey(key: string) {
  return request<ClaudeKeyState>('/api/assistant/claude-key', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ key }),
  })
}

export function forgetClaudeKey() {
  return request<ClaudeKeyState>('/api/assistant/claude-key', { method: 'DELETE' })
}

export function listClaudeModels() {
  return request<{ models: ClaudeModel[] }>('/api/assistant/claude-models', { method: 'POST' })
}

/* ------------------------------------------------------------------ */
/* Recovery                                                            */
/* ------------------------------------------------------------------ */

export interface SleepDay {
  day: string
  start_time: string | null
  end_time: string | null
  duration_s: number | null
  deep_s: number | null
  light_s: number | null
  rem_s: number | null
  awake_s: number | null
  sleep_score: number | null
  avg_hr_bpm: number | null
  avg_spo2_pct: number | null
  avg_respiration_brpm: number | null
  avg_hrv_ms: number | null
  restless_count: number | null
  source: string
}

export interface HrvDay {
  day: string
  last_night_avg_ms: number | null
  last_night_5min_high_ms: number | null
  weekly_avg_ms: number | null
  baseline_low_ms: number | null
  baseline_high_ms: number | null
  /** A code from the source, not a sentence. Unknown codes are shown as they came. */
  status: string | null
  source: string
}

export interface DailySummary {
  day: string
  steps: number | null
  distance_m: number | null
  floors_climbed: number | null
  active_kcal: number | null
  total_kcal: number | null
  resting_hr_bpm: number | null
  min_hr_bpm: number | null
  max_hr_bpm: number | null
  avg_stress: number | null
  max_stress: number | null
  body_battery_min: number | null
  body_battery_max: number | null
  intensity_minutes_moderate: number | null
  intensity_minutes_vigorous: number | null
  spo2_avg_pct: number | null
  respiration_avg_brpm: number | null
  source: string
}

export interface TrendPoint {
  day: string
  value: number
}

export interface TrendFit {
  slope_per_day: number
  first_value: number
  last_value: number
  /** Days between the first and the last measured day. Not the window: it is usually shorter. */
  span_days: number
  change_over_span: number
}

export interface RecoveryTrend {
  metric: string
  unit: string
  better: 'higher' | 'lower' | null
  window_days: number
  days_with_data: number
  days_needed: number
  points: TrendPoint[]
  /** Absent below `days_needed`: the days are still sent, the claim about direction is not. */
  trend: TrendFit | null
}

export interface RecoveryResponse {
  sleep: SleepDay | null
  hrv: HrvDay | null
  daily: DailySummary | null
  window_days: number
  trends: RecoveryTrend[]
}

/** Everything the Recovery screen draws, in one request. */
export function getRecovery(days: number) {
  return request<RecoveryResponse>(`/api/recovery?days=${days}`)
}

/* ------------------------------------------------------------------ */
/* Body weight                                                         */
/* ------------------------------------------------------------------ */

/** A figure a day holds that did not win, so choosing one hides nothing. */
export interface WeightOther {
  source: 'garmin' | 'manual' | 'fit'
  kg: number
}

export interface WeightEntry {
  day: string
  /** Kilograms, always and unrounded. The unit system converts for display and nowhere else. */
  kg: number
  body_fat_pct: number | null
  muscle_mass_kg: number | null
  body_water_pct: number | null
  bmi: number | null
  source: 'garmin' | 'manual' | 'fit'
  /** Whether this application owns the row. A synced one would come back on the next sync. */
  editable: boolean
  others: WeightOther[]
}

/**
 * Shares `RecoveryTrend`'s shape, and its restraint: no line below `days_needed`.
 *
 * An alias rather than an empty extension, which lints as equivalent to its supertype. The name
 * is kept because the backend has a `WeightTrend` of its own and the two should read alike; what
 * differs is only that `better` is always null here.
 */
export type WeightTrend = RecoveryTrend

export interface WeightResponse {
  /** The athlete's today, resolved from their zone. The browser's own clock is not it. */
  today: string
  window_days: number
  entries: WeightEntry[]
  trend: WeightTrend
}

/** The log and the trend in one request, so the table and the chart cannot disagree. */
export function getWeight(days: number) {
  return request<WeightResponse>(`/api/weight?days=${days}`)
}

/** Records or replaces the athlete's own figure for a day. Kilograms, never pounds. */
export function logWeight(body: { day: string; kg: number; body_fat_pct?: number | null }) {
  return request<WeightEntry>('/api/weight', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

/** Removes the athlete's own figure. A synced row for the same day survives and reappears. */
export function removeWeight(day: string) {
  return requestNoContent(`/api/weight/${day}`, { method: 'DELETE' })
}

/* ------------------------------------------------------------------ */
/* Fasting                                                              */
/* ------------------------------------------------------------------ */

/**
 * One fast. Times are instants in UTC. `ended_at` and `duration_s` are `null` while it runs; the
 * screen counts from `started_at` with its own clock, and the server never counts.
 */
export interface Fast {
  fast_id: number
  started_at: string
  ended_at: string | null
  goal_hours: number | null
  note: string | null
  duration_s: number | null
}

export interface FastLog {
  running: Fast | null
  ended: Fast[]
  ended_total: number
  limit: number
  offset: number
  /** Tells "no goal last time" apart from "never fasted", which a null goal alone cannot. */
  has_fasted: boolean
  last_goal_hours: number | null
}

export function getFasts(limit = 20, offset = 0) {
  return request<FastLog>(`/api/fasts?limit=${limit}&offset=${offset}`)
}

/** Starts a fast. `started_at` carries an offset; left out, the server's now is used. */
export function startFast(body: {
  started_at?: string
  goal_hours: number | null
  note?: string | null
}) {
  return request<Fast>('/api/fasts', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function endFast(fastId: number, endedAt?: string) {
  return request<Fast>(`/api/fasts/${fastId}/end`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(endedAt ? { ended_at: endedAt } : {}),
  })
}

/**
 * Corrects a fast. Only the fields present are changed: `goal_hours` and `note` sent as `null`
 * clear them, and the start and end cannot be cleared.
 */
export function changeFast(
  fastId: number,
  body: { started_at?: string; ended_at?: string; goal_hours?: number | null; note?: string | null },
) {
  return request<Fast>(`/api/fasts/${fastId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function deleteFast(fastId: number) {
  return requestNoContent(`/api/fasts/${fastId}`, { method: 'DELETE' })
}

// -- energy balance --------------------------------------------------------

/** Why a day has no balance: no diary entry, no figure from Garmin, or not over yet. */
export type BalanceGap = 'not_logged' | 'no_expenditure' | 'day_not_over'

/**
 * One day of energy eaten against energy burned, in kilocalories.
 *
 * `intake_kcal` is `null` on a day nobody logged, which is not a day of nothing eaten, and
 * `balance_kcal` exists only when `gaps` is empty. A deficit is negative.
 */
export interface BalanceDay {
  day: string
  intake_kcal: number | null
  intake_estimated_kcal: number | null
  entries: number
  unconfirmed: number
  expenditure_kcal: number | null
  active_kcal: number | null
  bmr_kcal: number | null
  balance_kcal: number | null
  gaps: BalanceGap[]
}

/** The range over the days that have a balance, and how many days lacked one, by reason. */
export interface BalanceSummary {
  days: number
  counted_days: number
  total_balance_kcal: number | null
  mean_balance_kcal: number | null
  intake_kcal: number | null
  intake_estimated_kcal: number | null
  expenditure_kcal: number | null
  unconfirmed: number
  gap_days: Record<BalanceGap, number>
}

export interface BalanceResponse {
  today: string
  first_day: string
  last_day: string
  days: BalanceDay[]
  summary: BalanceSummary
}

/** *days* days ending on *last*, oldest first. */
export function getBalance(last: string, days: number) {
  return request<BalanceResponse>(`/api/balance?last=${last}&days=${days}`)
}

// -- charts ----------------------------------------------------------------

/** One entry of the chart catalogue. Every value is SI; the browser converts for display. */
export interface ChartMetricInfo {
  metric: string
  group: 'training' | 'recovery' | 'body' | 'energy'
  unit: string
  period: 'week' | 'day'
  marks: 'bars' | 'points'
  ranges: number[]
  default_range: number
  by_sport: boolean
  fit: boolean
}

export interface ChartCatalogue {
  metrics: ChartMetricInfo[]
  max_charts: number
  max_points: number
}

/** One week (its Monday) or one day. `value` is null for a day the diary holds nothing for. */
export interface ChartPoint {
  day: string
  value: number | null
  complete: boolean
  gaps: string[]
  estimated_kcal: number | null
}

export interface ChartSeries {
  metric: string
  unit: string
  period: 'week' | 'day'
  marks: 'bars' | 'points'
  range: number
  sport: string | null
  first_day: string
  last_day: string
  points: ChartPoint[]
  fit: TrendFit | null
  days_with_data: number | null
  days_needed: number | null
}

/** One chart of a layout: identifiers only, never a label, a unit or a date. */
export interface ChartSpec {
  metric: string
  range: number
  sport: string | null
}

export interface StoredChart extends ChartSpec {
  /** Why this version cannot draw it, or null. */
  problem: string | null
}

export interface ChartLayout {
  chart_layout_id: number
  name: string
  charts: StoredChart[]
  /** Set, with no charts, when the stored row is not one this version can read. */
  problem: string | null
  updated_at: string
}

export function getChartCatalogue() {
  return request<ChartCatalogue>('/api/charts/catalogue')
}

export function getChartSeries(chart: ChartSpec) {
  const query = new URLSearchParams({ metric: chart.metric, range: String(chart.range) })
  if (chart.sport) query.set('sport', chart.sport)
  return request<ChartSeries>(`/api/charts/series?${query.toString()}`)
}

export function listChartLayouts() {
  return request<{ layouts: ChartLayout[] }>('/api/charts/layouts')
}

export function createChartLayout(name: string, charts: ChartSpec[]) {
  return request<ChartLayout>('/api/charts/layouts', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, charts }),
  })
}

export function updateChartLayout(id: number, name: string, charts: ChartSpec[]) {
  return request<ChartLayout>(`/api/charts/layouts/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, charts }),
  })
}

export function deleteChartLayout(id: number): Promise<void> {
  return requestNoContent(`/api/charts/layouts/${id}`, { method: 'DELETE' })
}

// -- nutrition -------------------------------------------------------------

/** How many meals a diary can have; `diary.MEAL_SLOTS_MAX` on the server, which enforces it. */
export const MEAL_SLOTS_MAX = 12

/** One of the diary's meals as the Settings screen edits it. */
export interface EditableMealSlot {
  meal_slot_id: number
  name: string
  position: number
  /** Entries it holds on every day together; a meal with any cannot be removed. */
  entries: number
}

export function getMealSlots(): Promise<EditableMealSlot[]> {
  return request<EditableMealSlot[]>('/api/meal-slots')
}

export function addMealSlot(name: string): Promise<EditableMealSlot> {
  return request<EditableMealSlot>('/api/meal-slots', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  })
}

export function renameMealSlot(id: number, name: string): Promise<EditableMealSlot> {
  return request<EditableMealSlot>(`/api/meal-slots/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  })
}

export function orderMealSlots(ids: number[]): Promise<EditableMealSlot[]> {
  return request<EditableMealSlot[]>('/api/meal-slots/order', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ meal_slot_ids: ids }),
  })
}

export function removeMealSlot(id: number): Promise<void> {
  return requestNoContent(`/api/meal-slots/${id}`, { method: 'DELETE' })
}

export interface FoodItem {
  food_item_id: number
  ean: string | null
  name: string
  brand: string | null
  kcal_100g: number
  protein_100g: number
  carbs_100g: number
  fat_100g: number
  sugars_100g: number | null
  saturated_fat_100g: number | null
  fiber_100g: number | null
  salt_100g: number | null
  serving_g: number | null
  source: string
}

/**
 * One product by barcode, and where it came from. Only `service` sent anything out of the
 * house; `from_cache` is true for the other two.
 */
export interface OffLookup {
  product: FoodItem
  from_cache: boolean
  origin: 'database' | 'catalogue' | 'service'
}

/**
 * One Open Food Facts search hit: a product that might be the one, never a stored product.
 *
 * `kcal_100g` comes from the search index, which answers 32-bit figures, so it is here to tell
 * two products apart and is never recorded. `complete` says whether the hit carries the four
 * figures a diary entry needs; confirming a candidate fetches the product itself by barcode.
 */
export interface OffCandidate {
  ean: string
  name: string
  brand: string | null
  quantity: string | null
  kcal_100g: number | null
  complete: boolean
}

export interface UsedFoodItem extends FoodItem {
  uses: number
  last_day: string
}

export interface DiaryEntry {
  food_log_id: number
  meal_slot_id: number
  food_item_id: number | null
  recipe_id: number | null
  name: string
  grams: number
  kcal: number
  protein_g: number
  carbs_g: number
  fat_g: number
  estimated: boolean
  estimate_basis: string | null
  confirmed: boolean
}

export interface DiaryTotals {
  kcal: number
  protein_g: number
  carbs_g: number
  fat_g: number
  estimated_kcal: number
  unconfirmed: number
}

export interface DiarySlot {
  meal_slot_id: number
  name: string
  position: number
  entries: DiaryEntry[]
  totals: DiaryTotals
}

export interface NutritionTarget {
  weekday: number
  kcal: number
  protein_g: number | null
  carbs_g: number | null
  fat_g: number | null
  water_ml: number | null
}

export interface AppliedTarget extends NutritionTarget {
  is_override: boolean
}

export interface WaterEntry {
  water_log_id: number
  ml: number
  logged_at: string
}

export interface DiaryDay {
  day: string
  slots: DiarySlot[]
  totals: DiaryTotals
  target: AppliedTarget | null
  water: WaterEntry[]
  water_ml: number
}

/** One day of the diary, whole: slots, entries, totals, target and water in one request. */
export function getDiary(day?: string) {
  return request<DiaryDay>(`/api/nutrition${day ? `?day=${day}` : ''}`)
}

/**
 * Log a portion.
 *
 * There are no energy or macronutrient arguments, deliberately: the server computes them from
 * the stored product, so nothing the browser believes can reach the diary as a measurement.
 */
/** Why one value of a proposed row cannot be saved as it stands. */
export interface PhotoProblem {
  field: string
  code: string
}

/** One food a vision model proposed. A figure it left out or wrote as text is null. */
export interface PhotoRow {
  name: string
  grams: number | null
  kcal_100g: number | null
  protein_100g: number | null
  carbs_100g: number | null
  fat_100g: number | null
  problems: PhotoProblem[]
}

/** The diary's own ranges, so a figure can be marked as it is typed. */
export interface PhotoLimits {
  name_max: number
  grams_max: number
  kcal_100g_max: number
  grams_100g_max: number
}

export interface PhotoProposal {
  model: string
  seconds: number
  rows: PhotoRow[]
  limits: PhotoLimits
}

/**
 * Send a photograph to the local model and get its proposal back. Nothing is stored.
 *
 * The image is the request body itself, not a multipart form: the server would spool a form's
 * file larger than 1 MiB to a temporary file, and a photograph of somebody's table has no
 * business on disk even for a moment.
 */
export function readPhoto(image: Blob, language: string, signal?: AbortSignal) {
  return request<PhotoProposal>(`/api/nutrition/photo?language=${encodeURIComponent(language)}`, {
    method: 'POST',
    headers: { 'Content-Type': image.type },
    body: image,
    signal,
  })
}

/** One guessed portion, figures per 100 g, with what the guess rests on. */
/**
 * One guessed portion: a food named here with its four figures per 100 g, or one of the person's
 * stored products, whose name and figures the server reads itself. Either way the weight is the
 * guess, so either is stored as an estimate to confirm.
 */
export type EstimateIn =
  | {
      name: string
      grams: number
      kcal_100g: number
      protein_100g: number
      carbs_100g: number
      fat_100g: number
      basis: string
    }
  | { food_item_id: number; grams: number; basis: string }

/** Store guessed portions in one meal, as estimates to confirm: all of them or none. */
export function logEstimates(day: string, mealSlotId: number, estimates: EstimateIn[]) {
  return request<DiaryEntry[]>('/api/nutrition/estimates', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ day, meal_slot_id: mealSlotId, estimates }),
  })
}

export function logFood(body: {
  day: string
  meal_slot_id: number
  food_item_id: number
  grams: number
}) {
  return request<DiaryEntry>('/api/nutrition/entries', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function changeEntry(id: number, body: { grams?: number; confirmed?: boolean }) {
  return request<DiaryEntry>(`/api/nutrition/entries/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function removeEntry(id: number): Promise<void> {
  return requestNoContent(`/api/nutrition/entries/${id}`, { method: 'DELETE' })
}

export function logWater(body: { day: string; ml: number }) {
  return request<WaterEntry>('/api/nutrition/water', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function removeWater(id: number): Promise<void> {
  return requestNoContent(`/api/nutrition/water/${id}`, { method: 'DELETE' })
}

export function copyDiary(body: { source: string; target: string; meal_slot_id?: number }) {
  return request<{ copied: number }>('/api/nutrition/copy', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

/**
 * A recipe and what it holds.
 *
 * Every figure is `null` for a recipe with no ingredients yet: nothing has been entered, which
 * is not the same as a dish that contains nothing, and the screen says so rather than drawing a
 * zero. Three weights come back -- what went in, what came out, and which of the two the
 * per-100 g figures were divided by -- so the cooking loss can be shown rather than hidden.
 */
export interface Recipe {
  recipe_id: number
  name: string
  portions: number
  note: string | null
  ingredients: RecipeIngredient[]
  ingredient_weight_g: number | null
  total_weight_g: number | null
  weight_g: number | null
  portion_g: number | null
  kcal: number | null
  protein_g: number | null
  carbs_g: number | null
  fat_g: number | null
  kcal_100g: number | null
  protein_100g: number | null
  carbs_100g: number | null
  fat_100g: number | null
}

export interface RecipeIngredient {
  position: number
  food_item_id: number
  grams: number
  name: string
  brand: string | null
  kcal_100g: number
  protein_100g: number
  carbs_100g: number
  fat_100g: number
}

export interface RecipeWrite {
  name?: string
  portions?: number
  total_weight_g?: number | null
  clear_total_weight?: boolean
  note?: string | null
  ingredients?: { food_item_id: number; grams: number }[]
}

export function getRecipes() {
  return request<Recipe[]>('/api/recipes')
}

export function createRecipe(body: RecipeWrite & { name: string }) {
  return request<Recipe>('/api/recipes', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function changeRecipe(id: number, body: RecipeWrite) {
  return request<Recipe>(`/api/recipes/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function removeRecipe(id: number): Promise<void> {
  return requestNoContent(`/api/recipes/${id}`, { method: 'DELETE' })
}

/**
 * Log a portion of a dish, in grams of the finished dish.
 *
 * No energy argument here either: the server reads the recipe's ingredients and computes what
 * the weight carries, so a recipe entry is as measured as a product entry.
 */
export function logRecipe(body: {
  day: string
  meal_slot_id: number
  recipe_id: number
  grams: number
}) {
  return request<DiaryEntry>('/api/nutrition/recipe-entries', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function searchFood(query: string, limit = 20) {
  return request<FoodItem[]>(`/api/food?query=${encodeURIComponent(query)}&limit=${limit}`)
}

/**
 * One product by barcode, stored on the way through: from the user's own products, then the
 * imported catalogue, then Open Food Facts. `origin` says which; only `service` sent anything out.
 *
 * `POST` although it reads: it may reach a service outside this computer, takes seconds when that
 * service is slow, and is pressed deliberately.
 */
export function lookupBarcode(ean: string) {
  return request<OffLookup>('/api/off/lookup', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ean }),
  })
}

/**
 * Candidates from Open Food Facts for a name. Nothing is stored by a search.
 *
 * Never wired to a keystroke: the service allows ten searches a minute and asks in as many words
 * that it not be used as you type.
 */
export function searchOpenFoodFacts(query: string) {
  return request<OffCandidate[]>('/api/off/search', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query }),
  })
}

/* ------------------------------------------------------------------ */
/* The imported Open Food Facts catalogue, and the jobs that fill it.   */
/* ------------------------------------------------------------------ */

/** One background job as it stands: the same shape on the job stream and in a status answer. */
export interface JobState {
  kind: string
  state: 'running' | 'finished' | 'failed' | 'cancelled'
  started_at: string
  finished_at: string | null
  /** Units of work done and in all: rows of the file, for an import. */
  done: number
  total: number | null
  /** Set when it failed or was cancelled; a key under `error.` in the dictionaries. */
  code: string | null
  result: Record<string, unknown> | null
}

/** What an import reports when it finishes, as `JobState.result` carries it. */
export interface CatalogueImportResult {
  rows_in_file: number
  accepted: number
  products: number
  duplicates: number
  replaced: number
  /** Rows refused, by reason: `no_barcode`, `no_name`, `implausible`, `incomplete`. */
  refused: Record<string, number>
  catalogue_products: number
}

export interface CatalogueStatus {
  products: number
  imported_at: string | null
  /** The import running now, or the last one since the application started. */
  job: JobState | null
  /** The file last imported from, to save typing it again. */
  last_file: string
  /** Parquet files in the Downloads folder, newest first: the likely place a dump was saved. */
  suggestions: string[]
}

export interface CatalogueDump {
  path: string
  rows: number
  size_bytes: number
}

export function catalogueStatus() {
  return request<CatalogueStatus>('/api/catalogue')
}

/** Reads only the file's footer: whether it is a dump this can import, and how many rows. */
export function checkCatalogueFile(path: string) {
  return request<CatalogueDump>('/api/catalogue/check', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path }),
  })
}

/** Start an import. The answer is the job's first state; the rest arrives on the job stream. */
export function importCatalogue(path: string) {
  return request<JobState>('/api/catalogue/import', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path }),
  })
}

export function cancelCatalogueImport() {
  return request<JobState>('/api/catalogue/import', { method: 'DELETE' })
}

export function clearCatalogue() {
  return request<{ removed: number }>('/api/catalogue', { method: 'DELETE' })
}

/**
 * Candidates from the imported catalogue, which is on this computer: no request leaves it, so
 * this works offline. Choosing one goes through `lookupBarcode`, which copies it into the user's
 * own products.
 */
export function searchCatalogue(query: string, limit = 20) {
  return request<OffCandidate[]>(
    `/api/catalogue/search?query=${encodeURIComponent(query)}&limit=${limit}`,
  )
}

export function recentFood(limit = 20) {
  return request<UsedFoodItem[]>(`/api/food/recent?limit=${limit}`)
}

export function createFood(body: Partial<FoodItem> & { name: string; kcal_100g: number }) {
  return request<FoodItem>('/api/food', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

/** Every target row: the everyday one (weekday -1) first, then the weekdays with their own. */
export function getNutritionTargets(): Promise<NutritionTarget[]> {
  return request<NutritionTarget[]>('/api/nutrition/targets')
}

/** Give one weekday back to the everyday target. */
export function clearNutritionTarget(weekday: number): Promise<void> {
  return requestNoContent(`/api/nutrition/targets/${weekday}`, { method: 'DELETE' })
}

export function setNutritionTarget(body: {
  weekday: number
  kcal: number
  protein_g?: number | null
  carbs_g?: number | null
  fat_g?: number | null
  water_ml?: number | null
}) {
  return request<NutritionTarget>('/api/nutrition/targets', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

/* ------------------------------------------------------------------ */
/* Garmin Connect: the sign-in and the sync (ADR 0020).                 */
/* ------------------------------------------------------------------ */

export type GarminStreamName = 'activities' | 'daily_summary' | 'sleep' | 'hrv'

export interface GarminStream {
  stream: GarminStreamName
  /** The newest day stored for good; `null` before the first sync. */
  through: string | null
  last_run_at: string | null
}

export interface GarminStatus {
  connected: boolean
  offline: boolean
  /** A sign-in is waiting for the code Garmin sent. */
  waiting_for_code: boolean
  /** How the account stands after its last sync. */
  state: 'never' | 'ok' | 'cancelled' | 'rate_limited' | 'auth_rejected' | 'unreachable'
  code: string | null
  last_run_at: string | null
  /** When the schedule runs it next; `null` while it will not run at all. */
  next_due: string | null
  interval_hours: number
  backfill_days: number
  streams: GarminStream[]
  job: JobState | null
}

/** What a finished sync reports, as `JobState.result` carries it. */
export interface GarminSyncResult {
  days: Record<'daily_summary' | 'sleep' | 'hrv', number>
  activities: Record<'imported' | 'duplicate' | 'unsupported' | 'error' | 'skipped', number>
}

export interface GarminSignIn {
  second_factor: boolean
  login: string | null
}

export function garminStatus() {
  return request<GarminStatus>('/api/garmin')
}

/** The password goes to the server once, which hands it to the library and keeps nothing. */
export function garminSignIn(email: string, password: string) {
  return request<GarminSignIn>('/api/garmin/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  })
}

export function garminSecondFactor(login: string, code: string) {
  return request<GarminSignIn>('/api/garmin/login/code', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ login, code }),
  })
}

export function garminSignOut() {
  return request<GarminStatus>('/api/garmin/logout', { method: 'POST' })
}

export function garminSync() {
  return request<JobState>('/api/garmin/sync', { method: 'POST' })
}

export function cancelGarminSync() {
  return request<JobState>('/api/garmin/sync/cancel', { method: 'POST' })
}
