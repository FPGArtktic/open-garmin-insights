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
}

export interface ActivityDetail {
  activity: ActivitySummary
  laps: ActivityLap[]
  hr_zones: HeartRateZone[]
  series: ActivitySeries
  has_route: boolean
}

export interface SportCount {
  sport: string
  activities: number
  distance_m: number
  duration_s: number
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
