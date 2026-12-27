<script lang="ts">
  /**
   * One activity: its figures, its laps, its time in heart-rate zones and its recorded series.
   *
   * Every number here was computed by the backend from the FIT file; nothing is derived in the
   * browser beyond unit conversion and formatting.
   */
  import { getActivity, type ActivityDetail } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import Chart from '../lib/components/Chart.svelte'
  import DataTable, { type Column, type Row } from '../lib/components/DataTable.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import ProgressBar from '../lib/components/ProgressBar.svelte'
  import PoolPanel from './PoolPanel.svelte'
  import RangeSelection from './RangeSelection.svelte'
  import RouteMap from './RouteMap.svelte'
  import SessionTypePanel from './SessionTypePanel.svelte'
  import StrengthPanel from './StrengthPanel.svelte'
  import StatRow, { type Stat } from '../lib/components/StatRow.svelte'
  import { formatDate, formatDuration, formatNumber, t } from '../lib/i18n/index.svelte'
  import {
    elevationUnit,
    formatDistance,
    formatElevation,
    formatPace,
    formatSpeed,
    formatSwimPace,
    paceSecondsPerUnit,
    paceUnit,
    recorded,
    speedUnit,
    swimPaceSeconds,
    swimPaceUnit,
    toDisplayElevation,
    toDisplaySpeed,
  } from '../lib/units.svelte'
  import { leaveFor, link } from '../lib/router.svelte'
  import { measureOf, sportColour, sportLabel } from '../lib/sport'
  import { zoneBands, zoneColour, zoneRange } from '../lib/zones'

  let { activityId }: { activityId: string } = $props()

  let detail = $state<ActivityDetail | null>(null)
  let failure = $state<string | null>(null)
  /** One stretch, in elapsed seconds, shared by every chart of the activity. */
  let selection = $state<{ start: number; end: number } | null>(null)
  /** The laps that stretch shares time with, as the server reported them. */
  let selectedLaps = $state<number[]>([])

  $effect(() => {
    const wanted = activityId
    let cancelled = false
    void (async () => {
      detail = null
      failure = null
      selection = null
      try {
        const loaded = await getActivity(wanted)
        if (!cancelled) detail = loaded
      } catch (error) {
        if (!cancelled) failure = error instanceof Error ? error.message : 'error'
      }
    })()
    return () => {
      cancelled = true
    }
  })

  const measure = $derived(detail ? measureOf(detail.activity.sport) : 'speed')
  // Pace and swim pace are both a time over a distance: same label, same inverted chart, same
  // "lower is better". Only the unit and the distance they are measured over differ.
  const timed = $derived(measure !== 'speed')
  // `sub_sport` is what makes a gym session reach `--sport-strength`: its FIT `sport` is
  // `training`, so a mapping given the sport alone never gets there.
  const colour = $derived(
    detail
      ? sportColour(detail.activity.sport, detail.activity.sub_sport)
      : 'var(--sport-other)',
  )

  /** Pace, speed or swim pace, whichever the sport is read in, in the chosen unit system. */
  function rate(speed: number | null): { value: string; unit: string } {
    if (speed == null) return { value: '–', unit: rateUnit }
    if (measure === 'swimPace') return formatSwimPace(speed)
    return measure === 'pace' ? formatPace(speed) : formatSpeed(speed)
  }

  const rateUnit = $derived(
    measure === 'swimPace' ? swimPaceUnit() : measure === 'pace' ? paceUnit() : speedUnit(),
  )

  const stats = $derived.by<Stat[]>(() => {
    if (!detail) return []
    const a = detail.activity
    // `recorded` because a watch writes 0.0, not an empty field, for an activity that covered no
    // ground. Without it a gym session reads as nought metres at nought km/h, which the table
    // beside it already refused to say.
    const metres = recorded(a.distance_m)
    const distance = metres == null ? null : formatDistance(metres)
    const list: Stat[] = [
      {
        label: t('activity.distance'),
        value: distance?.value ?? '–',
        unit: distance?.unit,
        tone: 'accent',
      },
      {
        label: t('activity.movingTime'),
        value: formatDuration(a.moving_duration_s ?? a.duration_s ?? 0),
      },
      { label: t('activity.elapsedTime'), value: formatDuration(a.duration_s ?? 0) },
      {
        label: timed ? t('activity.avgPace') : t('activity.avgSpeed'),
        ...rate(recorded(a.avg_speed_mps)),
      },
      // The fastest sample goes through the same `rate()` as the average, so on a pace sport it
      // comes out as a pace. Calling that "top speed" labels a number in minutes as a speed.
      {
        label: timed ? t('activity.bestPace') : t('activity.maxSpeed'),
        ...rate(recorded(a.max_speed_mps)),
      },
    ]
    if (a.avg_hr_bpm != null) {
      list.push({
        label: t('activity.avgHeartRate'),
        value: formatNumber(a.avg_hr_bpm),
        unit: t('units.bpm'),
      })
    }
    if (a.max_hr_bpm != null) {
      list.push({
        label: t('activity.maxHeartRate'),
        value: formatNumber(a.max_hr_bpm),
        unit: t('units.bpm'),
      })
    }
    if (a.elevation_gain_m != null) {
      list.push({
        label: t('activity.elevationGain'),
        ...formatElevation(a.elevation_gain_m),
      })
    }
    if (a.kcal != null) {
      list.push({ label: t('activity.energy'), value: formatNumber(a.kcal), unit: t('units.kcal') })
    }
    return list
  })

  const lapColumns = $derived<Column[]>([
    { key: 'index', label: t('activity.lap'), numeric: true, width: '4rem' },
    { key: 'distance', label: t('activity.distance'), numeric: true },
    { key: 'duration', label: t('activity.movingTime'), numeric: true },
    { key: 'rate', label: timed ? t('activity.avgPace') : t('activity.avgSpeed'), numeric: true },
    { key: 'hr', label: t('activity.avgHeartRate'), numeric: true },
    { key: 'ascent', label: t('activity.elevationGain'), numeric: true },
  ])

  const lapRows = $derived<Row[]>(
    (detail?.laps ?? []).map((lap) => {
      const metres = recorded(lap.distance_m)
      const distance = metres == null ? null : formatDistance(metres)
      return {
        index: formatNumber(lap.lap_index + 1),
        distance: distance ? `${distance.value} ${distance.unit}` : '–',
        duration: formatDuration(lap.duration_s ?? 0),
        rate: (({ value, unit }) => `${value} ${unit}`)(rate(recorded(lap.avg_speed_mps))),
        hr: lap.avg_hr_bpm == null ? '–' : `${formatNumber(lap.avg_hr_bpm)} ${t('units.bpm')}`,
        ascent: (() => {
          if (lap.elevation_gain_m == null) return '–'
          const gain = formatElevation(lap.elevation_gain_m)
          return `${gain.value} ${gain.unit}`
        })(),
      }
    }),
  )


  /** The zone ranges the heart-rate chart colours itself by. */
  const bands = $derived(zoneBands(detail?.hr_zones ?? []))

  const zoneTotal = $derived(
    (detail?.hr_zones ?? []).reduce((sum, zone) => sum + (zone.duration_s ?? 0), 0),
  )

  /**
   * Pace in seconds per kilometre, which is what a runner reads. A sample at or near standstill
   * has no pace, so it becomes a gap rather than a spike the axis would then have to accommodate.
   */
  const paceSeries = $derived(
    (detail?.series.speed_mps ?? []).map((speed) =>
      speed == null ? null : measure === 'swimPace' ? swimPaceSeconds(speed) : paceSecondsPerUnit(speed),
    ),
  )

  const altitudeSeries = $derived(
    (detail?.series.altitude_m ?? []).map((metres) =>
      metres == null ? null : toDisplayElevation(metres),
    ),
  )

  const speedSeries = $derived(
    (detail?.series.speed_mps ?? []).map((speed) =>
      speed == null ? null : toDisplaySpeed(speed),
    ),
  )

  /** Where the records end: past the last drawn point, which is its bucket's first time. */
  const seriesEnd = $derived(
    detail ? (detail.series.last_elapsed_s ?? detail.series.elapsed_s.at(-1) ?? 0) : 0,
  )

  function select(range: { start: number; end: number }): void {
    selection = range
  }

  /** Rows of the laps table, by position, that the selection touches. */
  const markedLaps = $derived(
    (detail?.laps ?? []).flatMap((lap, position) =>
      selectedLaps.includes(lap.lap_index) ? [position] : [],
    ),
  )
</script>

{#if failure}
  <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)}>
    {#snippet action()}
      <Button variant="secondary" onclick={() => leaveFor('/activities')}>
        {t('activity.back')}
      </Button>
    {/snippet}
  </ErrorState>
{:else if !detail}
  <LoadingState label={t('state.loading')} rows={5} />
{:else}
  {@const loaded = detail}
  <div class="back">
    <Button variant="quiet" onclick={() => leaveFor('/activities')}>← {t('activity.back')}</Button>
  </div>

  <Panel
    title={detail.activity.name?.trim() ||
      sportLabel(detail.activity.sport, detail.activity.sub_sport)}
  >
    {#snippet actions()}
      <span class="sport" style:--dot={colour}>
        {sportLabel(loaded.activity.sport, loaded.activity.sub_sport)}
      </span>
      <Badge>{formatDate(loaded.activity.local_date, 'long')}</Badge>
      {#if loaded.has_route}<Badge tone="info">{t('activity.hasRoute')}</Badge>{/if}
    {/snippet}
    <StatRow {stats} />
  </Panel>

  {#if detail.session_type}
    <SessionTypePanel answer={detail.session_type} />
  {/if}

  {#if detail.strength}
    <StrengthPanel strength={detail.strength} />
  {:else if detail.activity.sub_sport === 'strength_training'}
    <Panel title={t('strength.title')} testid="strength-missing">
      <p class="missing">{t('strength.missing')}</p>
      <a href="/data" use:link>{t('strength.openData')}</a>
    </Panel>
  {/if}

  {#if detail.pool}
    <PoolPanel pool={detail.pool} />
  {:else if detail.activity.sport === 'swimming' && detail.activity.sub_sport === 'lap_swimming'}
    <Panel title={t('pool.title')} testid="pool-missing">
      <p class="missing">{t('pool.missing')}</p>
      <a href="/data" use:link>{t('pool.openData')}</a>
    </Panel>
  {/if}

  {#if detail.has_route}
    <RouteMap
      activityId={detail.activity.activity_id}
      {colour}
      sport={detail.activity.sport}
      subSport={detail.activity.sub_sport}
      localDate={detail.activity.local_date}
    />
  {/if}

  {#if detail.series.elapsed_s.length > 1}
    <Panel title={t('activity.chart')}>
      {#snippet actions()}
        {#if loaded.series.sampled_from > loaded.series.elapsed_s.length}
          <Badge>
            {t('activity.sampledFrom', {
              shown: loaded.series.elapsed_s.length,
              total: loaded.series.sampled_from,
            })}
          </Badge>
        {/if}
      {/snippet}
      <div class="charts">
        {#if detail.series.hr_bpm}
          <Chart
            label={t('activity.heartRate')}
            unit={t('units.bpm')}
            x={detail.series.elapsed_s}
            y={detail.series.hr_bpm}
            colour="var(--metric-heart-rate)"
            {bands}
            selectable
            {selection}
            onselect={select}
            xEnd={seriesEnd}
          />
        {/if}
        {#if detail.series.speed_mps && timed}
          <Chart
            label={t('activity.pace')}
            unit={rateUnit}
            x={detail.series.elapsed_s}
            y={paceSeries}
            {colour}
            inverted
            selectable
            {selection}
            onselect={select}
            xEnd={seriesEnd}
            format={(seconds) =>
              `${Math.floor(seconds / 60)}:${String(Math.round(seconds % 60)).padStart(2, '0')}`}
          />
        {:else if detail.series.speed_mps}
          <Chart
            label={t('activity.speed')}
            unit={rateUnit}
            x={detail.series.elapsed_s}
            y={speedSeries}
            {colour}
            selectable
            {selection}
            onselect={select}
            xEnd={seriesEnd}
            format={(value, decimals) => formatNumber(value, Math.max(1, decimals))}
          />
        {/if}
        {#if detail.series.altitude_m}
          <Chart
            label={t('activity.altitude')}
            unit={elevationUnit()}
            x={detail.series.elapsed_s}
            y={altitudeSeries}
            colour="var(--metric-altitude)"
            selectable
            {selection}
            onselect={select}
            xEnd={seriesEnd}
          />
        {/if}
        {#if detail.series.cadence_rpm}
          <Chart
            label={t('activity.cadence')}
            unit={t('units.rpm')}
            x={detail.series.elapsed_s}
            y={detail.series.cadence_rpm}
            colour="var(--metric-cadence)"
            selectable
            {selection}
            onselect={select}
            xEnd={seriesEnd}
          />
        {/if}
      </div>
    </Panel>

    <RangeSelection
      activityId={detail.activity.activity_id}
      end={seriesEnd}
      bind:selection
      {rate}
      rateLabel={timed ? t('activity.avgPace') : t('activity.avgSpeed')}
      onlaps={(laps) => (selectedLaps = laps)}
    />
  {/if}

  {#if detail.hr_zones.length > 0 && zoneTotal > 0}
    <Panel title={t('activity.heartRateZones')}>
      <div class="zones">
        {#each detail.hr_zones as zone (zone.zone_index)}
          <ProgressBar
            label="{t('activity.zone')} {zone.zone_index}{zoneRange(zone, t('units.bpm'))}"
            value={zone.duration_s ?? 0}
            target={zoneTotal}
            figures={formatDuration(zone.duration_s ?? 0)}
            colour={zoneColour(zone.zone_index, loaded.hr_zones.length)}
          />
        {/each}
      </div>
    </Panel>
  {/if}

  {#if detail.laps.length > 1}
    <Panel title={t('activity.laps')}>
      <DataTable
        columns={lapColumns}
        rows={lapRows}
        caption={t('activity.laps')}
        marked={markedLaps}
        markedLabel={t('selection.inSelection')}
      />
    </Panel>
  {/if}
{/if}

<style>
  .missing {
    margin: 0 0 var(--space-2);
    max-width: 72ch;
  }

  .back {
    margin-bottom: var(--space-3);
  }

  .charts {
    display: grid;
    gap: var(--space-5);
  }

  .zones {
    display: grid;
    gap: var(--space-3);
  }

  .sport {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .sport::before {
    content: '';
    width: 0.625rem;
    height: 0.625rem;
    border-radius: var(--radius);
    background: var(--dot);
  }
</style>
