<script lang="ts">
  /**
   * A pool swim, length by length, as the watch detected it.
   *
   * A "length" is the watch's detection of one, not a measured 25 m, and the measured files show
   * it: strokes in one length ran from 5 to 47 in a single session. So the distance is stated as
   * the count of lengths times the pool, every per-length figure is the primary view, a session
   * average is shown beside its breakdown by stroke and never instead of it, and a length that
   * does not fit the others of its stroke is flagged with the reason and can be left out.
   *
   * Pace is per 100 in the display system's unit, because that is what a swimmer reads. The pool
   * itself is written in the unit it was built in, whatever the display system: a 25 m pool stays
   * 25 m in an imperial interface. Rests are listed as rests and never enter a pace.
   */
  import { editLength, type PoolLength, type PoolLengths, type SwimFigures } from '../lib/api'
  import Button from '../lib/components/Button.svelte'
  import DataTable, { type Column, type Row } from '../lib/components/DataTable.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import StatRow, { type Stat } from '../lib/components/StatRow.svelte'
  import { formatDuration, formatNumber, t } from '../lib/i18n/index.svelte'
  import { flagReason, formatPoolLength, strokeLabel } from '../lib/recording'
  import { formatDistance, formatSwimPace } from '../lib/units.svelte'

  let { pool: given }: { pool: PoolLengths } = $props()

  let saved = $state<PoolLengths | null>(null)
  const pool = $derived(saved && saved.activity_id === given.activity_id ? saved : given)
  const summary = $derived(pool.summary)
  let saving = $state<number | null>(null)
  let failure = $state<string | null>(null)
  let announcement = $state('')

  const poolText = $derived.by(() => {
    if (pool.pool_length_m == null) return null
    const measure = formatPoolLength(pool.pool_length_m, pool.pool_length_unit)
    return `${measure.value} ${measure.unit}`
  })

  /** The number a swimmer counts lengths by. A rest is not a length swum. */
  const numbers = $derived.by(() => {
    const found: Record<number, number> = {}
    let count = 0
    for (const item of pool.lengths) {
      if (item.length_type === 'active') found[item.length_index] = ++count
    }
    return found
  })

  /** With its unit, as the laps table writes a pace: a heading set in capitals would turn the
   *  metres of "/100 m" into an "M". */
  function pace(speed: number | null): string {
    if (speed == null) return '–'
    const measure = formatSwimPace(speed)
    return `${measure.value} ${measure.unit}`
  }

  function distance(metres: number | null): string {
    if (metres == null) return '–'
    const measure = formatDistance(metres)
    return `${measure.value} ${measure.unit}`
  }

  function average(value: number | null): string {
    return value == null ? '–' : formatNumber(value, 1)
  }

  const stats = $derived.by((): Stat[] => {
    const shown: Stat[] = [{ label: t('pool.lengths'), value: formatNumber(summary.lengths) }]
    if (summary.distance_m != null) {
      const measure = formatDistance(summary.distance_m)
      shown.push({ label: t('activity.distance'), value: measure.value, unit: measure.unit })
    }
    shown.push({ label: t('pool.swimTime'), value: formatDuration(summary.duration_s) })
    if (summary.speed_mps != null) {
      const measure = formatSwimPace(summary.speed_mps)
      shown.push({ label: t('pool.pace'), value: measure.value, unit: measure.unit })
    }
    shown.push(
      { label: t('pool.avgSwolf'), value: average(summary.avg_swolf) },
      { label: t('pool.avgStrokes'), value: average(summary.avg_strokes) },
      { label: t('pool.rest'), value: formatDuration(summary.rest_s) },
    )
    if (pool.pool_length_m != null) {
      const measure = formatPoolLength(pool.pool_length_m, pool.pool_length_unit)
      shown.push({ label: t('pool.pool'), value: measure.value, unit: measure.unit })
    }
    return shown
  })

  const countDiffers = $derived(
    summary.num_lengths_reported != null &&
      summary.num_lengths_reported !== summary.length_messages,
  )

  const strokeColumns = $derived<Column[]>([
    { key: 'stroke', label: t('pool.columnStroke') },
    { key: 'lengths', label: t('pool.lengths'), numeric: true },
    { key: 'distance', label: t('pool.columnDistance'), numeric: true },
    { key: 'time', label: t('pool.columnTime'), numeric: true },
    { key: 'pace', label: t('pool.columnPace'), numeric: true },
    { key: 'swolf', label: t('pool.avgSwolf'), numeric: true, wrapHeading: true },
    { key: 'strokes', label: t('pool.avgStrokes'), numeric: true, wrapHeading: true },
  ])

  const strokeRows = $derived<Row[]>(
    pool.by_stroke.map((item: SwimFigures & { swim_stroke: string }) => ({
      stroke: strokeLabel(item.swim_stroke),
      lengths: formatNumber(item.lengths),
      distance: distance(item.distance_m),
      time: formatDuration(item.duration_s),
      pace: pace(item.speed_mps),
      swolf: average(item.avg_swolf),
      strokes: average(item.avg_strokes),
    })),
  )

  const columns = $derived<Column[]>([
    { key: 'length', label: t('pool.columnLength') },
    { key: 'stroke', label: t('pool.columnStroke') },
    { key: 'time', label: t('pool.columnTime'), numeric: true },
    { key: 'strokes', label: t('pool.columnStrokes'), numeric: true },
    { key: 'swolf', label: t('pool.columnSwolf'), numeric: true },
    { key: 'pace', label: t('pool.columnPace'), numeric: true },
    { key: 'check', label: t('pool.columnCheck'), wrap: true },
  ])

  function reasons(item: PoolLength): string[] {
    const found = item.flags.map(flagReason)
    return item.excluded ? [t('pool.leftOut'), ...found] : found
  }

  const rows = $derived<Row[]>(
    pool.lengths.map((item) => {
      const active = item.length_type === 'active'
      return {
        index: String(item.length_index),
        // Offered only where there is a reason to: a flagged length, or one already left out.
        offer: item.excluded ? 'count' : item.flags.length > 0 ? 'leave' : '',
        length: active ? formatNumber(numbers[item.length_index] ?? 0) : t('pool.restRow'),
        stroke: active ? strokeLabel(item.swim_stroke) : '',
        time: item.duration_s == null ? '–' : formatDuration(item.duration_s),
        strokes: active && item.strokes != null ? formatNumber(item.strokes) : '',
        swolf: item.swolf == null ? '' : formatNumber(item.swolf),
        pace: active ? pace(item.speed_mps) : '',
        check: reasons(item).join('; '),
      }
    }),
  )

  async function toggle(row: Row) {
    const index = Number(row.index)
    const leave = row.offer === 'leave'
    saving = index
    failure = null
    try {
      saved = await editLength(pool.activity_id, index, leave)
      announcement = leave ? t('pool.leftOut') : t('pool.countAgain')
    } catch (error) {
      failure = error instanceof Error ? error.message : 'request_failed'
    } finally {
      saving = null
    }
  }
</script>

{#snippet act(row: Row)}
  {#if row.offer}
    {@const number = numbers[Number(row.index)] ?? Number(row.index) + 1}
    <Button
      variant="quiet"
      disabled={saving !== null}
      onclick={() => toggle(row)}
      aria-label={row.offer === 'leave'
        ? t('pool.leaveOutLabel', { number })
        : t('pool.countAgainLabel', { number })}
      data-testid="pool-toggle"
    >
      {row.offer === 'leave' ? t('pool.leaveOut') : t('pool.countAgain')}
    </Button>
  {/if}
{/snippet}

<Panel title={t('pool.title')} testid="pool-panel">
  <div class="body">
    <StatRow {stats} />
    <div class="notes">
      <p class="basis">
        {poolText ? t('pool.basis', { pool: poolText }) : t('pool.noPool')}
      </p>
      {#if countDiffers}
        <p data-testid="pool-count-differs">
          {t('pool.countDiffers', {
            reported: formatNumber(summary.num_lengths_reported ?? 0),
            listed: formatNumber(summary.length_messages),
          })}
        </p>
      {/if}
      {#if summary.flagged_lengths > 0}
        <p class="warning" data-testid="pool-flagged">
          {t('pool.flagged', { count: summary.flagged_lengths })}
        </p>
      {/if}
      {#if summary.excluded_lengths > 0}
        <p>{t('pool.excluded', { count: summary.excluded_lengths })}</p>
      {/if}
    </div>
    <section aria-labelledby="pool-by-stroke" data-testid="pool-by-stroke">
      <h3 id="pool-by-stroke">{t('pool.byStroke')}</h3>
      <DataTable columns={strokeColumns} rows={strokeRows} caption={t('pool.byStrokeCaption')} />
    </section>
    <div data-testid="pool-table">
      <DataTable
        {columns}
        {rows}
        caption={t('pool.caption')}
        actions={act}
        actionsLabel={t('pool.actions')}
      />
    </div>
    {#if failure}<p class="failure" role="alert">{t(`error.${failure}`)}</p>{/if}
    <p class="visually-hidden" aria-live="polite">{announcement}</p>
  </div>
</Panel>

<style>
  /* One column that may shrink below its content: without `minmax(0, 1fr)` a grid item is as
     wide as its widest table, and the table's own sideways scroll never comes into play. */
  .body {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-4);
  }

  .notes {
    display: grid;
    gap: var(--space-2);
  }

  .notes p {
    margin: 0;
    font-size: var(--text-sm);
    max-width: 72ch;
  }

  .basis {
    color: var(--text-muted);
  }

  .warning {
    color: var(--warning);
  }

  h3 {
    margin: 0 0 var(--space-2);
    font-size: var(--text-md);
  }

  .failure {
    margin: 0;
    color: var(--danger);
    font-size: var(--text-sm);
  }
</style>
