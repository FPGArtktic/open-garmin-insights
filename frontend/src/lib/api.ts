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
