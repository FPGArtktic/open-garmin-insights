/**
 * Heart-rate zones as a colour scale.
 *
 * **The zone boundaries are the athlete's own.** They are read from the FIT file's `time_in_zone`
 * message, which carries whatever the watch was configured with for that session, so nothing here
 * invents a threshold. Across one athlete's own files the bounds drift as the watch re-estimates
 * maximum heart rate, which is why they are stored per activity rather than as one setting.
 *
 * Only the *colours* are this application's: a ramp from coolest to warmest, so a glance at a bar
 * or at the trace says how hard the session was. A colour therefore means "zone 3", never
 * "150 bpm" — two athletes with the same colour were in the same zone, not at the same pulse.
 *
 * The ramp is spread over however many zones the file reports rather than assuming a fixed count,
 * so a watch set to five zones still runs cool to warm across its five, and the hardest zone is
 * always the warmest colour.
 */

/** Steps the ramp defines: `--zone-0` through `--zone-6`. */
export const ZONE_STEPS = 7

/**
 * The token holding a zone's colour.
 *
 * `zoneCount` is how many zones this activity reported. Zone 0 means "below the first zone" and
 * keeps the neutral grey at the bottom of the ramp; the rest are spread over the warm steps.
 */
export function zoneColour(zoneIndex: number, zoneCount = ZONE_STEPS): string {
  if (zoneIndex <= 0) return 'var(--zone-0)'
  const working = Math.max(1, zoneCount - 1)
  const position = Math.min(working, zoneIndex) / working
  const step = Math.max(1, Math.min(ZONE_STEPS - 1, Math.round(position * (ZONE_STEPS - 1))))
  return `var(--zone-${step})`
}

export type Zone = {
  zone_index: number
  lower_bpm: number | null
  upper_bpm: number | null
}

export type Band = { from: number; to: number | null; colour: string }

/**
 * The zones as value ranges a chart can colour by, lowest first.
 *
 * A zone with no lower bound cannot be placed on an axis and is dropped. The top zone has no
 * upper bound in the FIT file, so it is left open and the chart carries its colour upwards.
 */
export function zoneBands(zones: Zone[]): Band[] {
  const count = zones.length
  return zones
    .filter((zone) => zone.lower_bpm != null)
    .slice()
    .sort((a, b) => (a.lower_bpm ?? 0) - (b.lower_bpm ?? 0))
    .map((zone) => ({
      from: zone.lower_bpm as number,
      to: zone.upper_bpm,
      colour: zoneColour(zone.zone_index, count),
    }))
}

/**
 * A zone's range as the zone bars show it, after its name. The top zone has no upper bound in
 * the FIT file, and "192–" reads as an unfinished sentence, so it is written as "192+".
 */
export function zoneRange(
  zone: { lower_bpm: number | null; upper_bpm: number | null },
  bpm: string,
): string {
  if (zone.lower_bpm == null) return ''
  const bound = zone.upper_bpm == null ? '+' : `\u2013${zone.upper_bpm}`
  return ` · ${zone.lower_bpm}${bound} ${bpm}`
}
