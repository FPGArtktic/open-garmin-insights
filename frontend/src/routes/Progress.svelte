<script lang="ts">
  /**
   * Progress inside one session type: every session plotted, a line only where there are enough
   * comparable ones, and the basis written out.
   *
   * Every figure comes from `/api/progress`, which is also the MCP tool `progress_trend`, so the
   * screen and the assistant can never disagree. Nothing is computed here but the conversion to
   * the displayed unit.
   */
  import { onMount } from 'svelte'

  import {
    getProgress,
    getProgressCatalogue,
    type ProgressAnswer,
    type ProgressCatalogue,
    type ProgressMetric,
    type ProgressSeries,
  } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import Chart from '../lib/components/Chart.svelte'
  import DataTable, { type Column, type Row } from '../lib/components/DataTable.svelte'
  import EmptyState from '../lib/components/EmptyState.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import { DAY_STEPS } from '../lib/charts'
  import { formatDate, formatDayMonth, t } from '../lib/i18n/index.svelte'
  import { heldConstantParts, progressScale, writeClimb } from '../lib/progress'
  import { leaveFor } from '../lib/router.svelte'
  import { sportColour, sportLabel } from '../lib/sport'
  import { formatDistance } from '../lib/units.svelte'

  /** A type whose sessions have nothing in common is not offered: there is nothing to compare. */
  const NOT_COMPARABLE = 'unclassified'

  let catalogue = $state<ProgressCatalogue | null>(null)
  let answer = $state<ProgressAnswer | null>(null)
  let failure = $state<string | null>(null)
  let loading = $state(false)

  let sport = $state('')
  let sessionType = $state('')
  /** Empty asks the backend for the type's first metric; the answer names which one it used. */
  let metric = $state<ProgressMetric | ''>('')

  function typesOf(chosen: string): [string, number][] {
    const counts = catalogue?.sports.find((entry) => entry.sport === chosen)?.counts ?? {}
    return Object.entries(counts).filter(([type, count]) => type !== NOT_COMPARABLE && count > 0)
  }

  /** The type with the most sessions: the one most likely to have a line to show. */
  function busiestType(chosen: string): string {
    const types = typesOf(chosen)
    types.sort((a, b) => b[1] - a[1])
    return types[0]?.[0] ?? ''
  }

  const sports = $derived(
    (catalogue?.sports ?? []).filter((entry) => typesOf(entry.sport).length > 0),
  )

  onMount(async () => {
    try {
      catalogue = await getProgressCatalogue()
      const first = sports[0]?.sport ?? ''
      sport = first
      sessionType = busiestType(first)
    } catch (error) {
      failure = error instanceof Error ? error.message : 'error'
    }
  })

  // One request per choice. The selects set all three at once in their handlers rather than
  // through effects that reset each other, so changing the sport sends one request, not three.
  $effect(() => {
    const query = { sport, session_type: sessionType, metric: metric || undefined }
    if (!query.sport || !query.session_type) return
    let cancelled = false
    loading = true
    void (async () => {
      try {
        const loaded = await getProgress(query)
        if (cancelled) return
        answer = loaded
        failure = null
      } catch (error) {
        if (!cancelled) failure = error instanceof Error ? error.message : 'error'
      } finally {
        if (!cancelled) loading = false
      }
    })()
    return () => {
      cancelled = true
    }
  })

  const sportOptions = $derived(
    sports.map((entry) => ({ value: entry.sport, label: sportLabel(entry.sport) })),
  )
  const typeOptions = $derived(
    typesOf(sport).map(([type, count]) => ({
      value: type,
      label: `${t(`sessionType.types.${type}`)} (${count})`,
    })),
  )
  const metricOptions = $derived(
    (catalogue?.metrics[sessionType] ?? []).map((name) => ({
      value: name,
      label: t(`progress.metric.${name}`),
    })),
  )

  function chooseSport(value: string) {
    sport = value
    sessionType = busiestType(value)
    metric = ''
  }

  function chooseType(value: string) {
    sessionType = value
    metric = ''
  }

  function writeDistance(metres: number): string {
    const distance = formatDistance(metres)
    return `${distance.value} ${distance.unit}`
  }

  function chartOf(series: ProgressSeries, unitSport: string) {
    const scale = progressScale(series.unit, unitSport)
    const zero = series.points.length ? Date.parse(series.points[0]!.local_date) : 0
    const dayOf = (iso: string) => Math.round((Date.parse(iso) - zero) / 86_400_000)
    const x = series.points.map((point) => dayOf(point.local_date))
    const fitted = series.trend
    return {
      scale,
      x,
      y: series.points.map((point) => scale.toChart(point.value)),
      // The fitted line is evaluated in SI at each session's day and converted afterwards, so a
      // pace line is the speed line turned into a pace, exactly as the points are.
      fit: fitted
        ? x.map((day) => scale.toChart(fitted.first_value + fitted.slope_per_day * day))
        : undefined,
      xFormat: (value: number) => formatDayMonth(new Date(zero + value * 86_400_000)),
    }
  }

  function heading(series: ProgressSeries): string {
    return heldConstantParts(series.held_constant, writeDistance).join(' · ')
  }

  function betterLabel(series: ProgressSeries, better: 'higher' | 'lower'): string {
    if (series.unit === 'mps') return t('progress.better.faster')
    return t(better === 'lower' ? 'progress.better.lower' : 'progress.better.higher')
  }

  /** Whether any session of *series* carries a grade-adjusted speed (outdoor runs only). */
  function graded(series: ProgressSeries): boolean {
    return series.points.some((point) => point.confounders.grade_adjusted_speed_mps != null)
  }

  /**
   * The session table's columns. Pace and grade-adjusted pace appear side by side, and only for
   * a series that has the second: it is a confounder shown beside the measurement, never in its
   * place, and a ride or a paddle has none.
   */
  function pointColumns(series: ProgressSeries): Column[] {
    return [
      { key: 'date', label: t('activity.date'), width: '8rem' },
      { key: 'name', label: t('activity.name'), link: true },
      { key: 'value', label: t('progress.value'), numeric: true, width: '9rem' },
      ...(graded(series)
        ? [
            { key: 'pace', label: t('progress.pace'), numeric: true, width: '7rem' },
            {
              key: 'graded',
              label: t('progress.gradeAdjusted'),
              numeric: true,
              width: '7rem',
              wrapHeading: true,
            },
          ]
        : []),
      { key: 'climb', label: t('progress.climb'), numeric: true, width: '7rem', wrapHeading: true },
      { key: 'yours', label: t('progress.typeSetBy'), width: '7rem', wrapHeading: true },
    ]
  }

  function pointRows(series: ProgressSeries, unitSport: string): Row[] {
    const scale = progressScale(series.unit, unitSport)
    const speed = progressScale('mps', unitSport)
    const write = (value: number | null) => (value == null ? '–' : speed.write(value))
    // Newest first, like the activity list; the chart reads left to right in time instead.
    return [...series.points].reverse().map((point) => ({
      href: `/activities/${encodeURIComponent(point.activity_id)}`,
      date: formatDate(point.local_date),
      name: point.name?.trim() || sportLabel(unitSport),
      value: scale.write(point.value),
      pace: write(point.confounders.speed_mps),
      graded: write(point.confounders.grade_adjusted_speed_mps),
      climb:
        point.confounders.elevation_gain_per_km_m == null
          ? '–'
          : writeClimb(point.confounders.elevation_gain_per_km_m),
      yours: point.overridden ? t('progress.byYou') : t('progress.byRules'),
    }))
  }

  const excludedColumns = $derived<Column[]>([
    { key: 'date', label: t('activity.date'), width: '8rem' },
    { key: 'name', label: t('activity.name'), link: true },
    { key: 'reason', label: t('progress.reasonColumn') },
  ])

  const excludedRows = $derived<Row[]>(
    (answer?.excluded ?? []).map((item) => ({
      href: `/activities/${encodeURIComponent(item.activity_id)}`,
      date: formatDate(item.local_date),
      name: item.name?.trim() || sportLabel(answer?.sport ?? ''),
      reason: t(`progress.reason.${item.reason}`),
    })),
  )
</script>

<div class="screen">
  <div class="back">
    <Button variant="quiet" onclick={() => leaveFor('/activities')}>← {t('activity.back')}</Button>
  </div>

  <Panel title={t('progress.title')} testid="progress" busy={loading && answer !== null}>
    {#if failure}
      <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
    {:else if !catalogue}
      <LoadingState label={t('state.loading')} rows={4} />
    {:else if !sports.length}
      <EmptyState
        testid="progress-empty"
        title={t('progress.emptyTitle')}
        body={t('progress.emptyBody')}
      />
    {:else}
      <div class="choices">
        <SelectField
          testid="progress-sport"
          label={t('activity.sport')}
          value={sport}
          options={sportOptions}
          onchange={chooseSport}
        />
        <SelectField
          testid="progress-type"
          label={t('sessionType.column')}
          value={sessionType}
          options={typeOptions}
          onchange={chooseType}
        />
        <SelectField
          testid="progress-metric"
          label={t('progress.metricLabel')}
          value={metric || answer?.metric || ''}
          options={metricOptions}
          onchange={(value: string) => (metric = value as ProgressMetric)}
        />
      </div>

      {#if !answer}
        <LoadingState label={t('state.loading')} rows={4} />
      {:else}
        <p class="basis" data-testid="progress-basis">
          {answer.first_day && answer.last_day
            ? t('progress.basis', {
                type: t(`sessionType.types.${answer.session_type}`),
                sport: sportLabel(answer.sport),
                first: formatDate(answer.first_day, 'long'),
                last: formatDate(answer.last_day, 'long'),
              })
            : t('progress.noSessions')}
        </p>
        <p class="about">{t(`progress.about.${answer.metric}`)}</p>

        {#each answer.series as series, index (heading(series))}
          {@const chart = chartOf(series, answer.sport)}
          <section class="series" data-testid="progress-series-{index}">
            <header class="series-head">
              <h3>{heading(series)}</h3>
              {#if chart.scale.unit}<span class="unit">{chart.scale.unit}</span>{/if}
              <Badge>
                {t('progress.sessions', {
                  count: series.sessions,
                  first: formatDate(series.first_day),
                  last: formatDate(series.last_day),
                })}
              </Badge>
              <span class="better">{betterLabel(series, answer.better)}</span>
            </header>

            <Chart
              label={t(`progress.metric.${answer.metric}`)}
              unit={chart.scale.unit}
              x={chart.x}
              y={chart.y}
              xFormat={chart.xFormat}
              xLabel={t('activity.date')}
              marks="points"
              xIncrs={DAY_STEPS}
              fit={chart.fit}
              fitLabel={t('progress.fittedLine')}
              inverted={chart.scale.inverted}
              format={chart.scale.tick}
              colour={sportColour(answer.sport)}
              height={170}
              caption={false}
            />

            {#if series.trend}
              <p class="change" data-testid="progress-change-{index}">
                {t('progress.change', {
                  from: chart.scale.write(series.trend.first_value),
                  to: chart.scale.write(series.trend.last_value),
                  count: series.trend.span_days,
                })}
              </p>
            {:else if series.withheld === 'water_moves_the_boat'}
              <p class="none" data-testid="progress-withheld-{index}">{t('progress.water')}</p>
            {:else}
              <p class="none" data-testid="progress-withheld-{index}">
                {t('progress.needMore', { count: answer.min_sessions, have: series.sessions })}
              </p>
            {/if}

            {#if graded(series)}
              <p class="about" data-testid="progress-grade-note-{index}">{t('progress.gradeNote')}</p>
            {/if}
            <DataTable
              columns={pointColumns(series)}
              rows={pointRows(series, answer.sport)}
              caption={heading(series)}
            />
          </section>
        {:else}
          <p class="none" data-testid="progress-no-series">{t('progress.noSeries')}</p>
        {/each}

        {#if answer.excluded.length}
          <section class="excluded" data-testid="progress-excluded">
            <h3>{t('progress.excludedTitle', { count: answer.excluded.length })}</h3>
            <p class="about">{t('progress.excludedIntro')}</p>
            <DataTable
              columns={excludedColumns}
              rows={excludedRows}
              caption={t('progress.excludedTitle', { count: answer.excluded.length })}
            />
          </section>
        {/if}
      {/if}
    {/if}
  </Panel>
</div>

<style>
  .screen {
    display: grid;
    gap: var(--space-4);
  }

  .choices {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(12rem, 16rem));
    gap: var(--space-3) var(--space-4);
    margin-bottom: var(--space-4);
  }

  .basis {
    margin: 0 0 var(--space-1);
    font-weight: 600;
  }

  .about {
    margin: 0 0 var(--space-4);
    max-width: 70ch;
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .series,
  .excluded {
    display: grid;
    gap: var(--space-3);
    padding-top: var(--space-4);
    margin-top: var(--space-4);
    border-top: var(--border-width) solid var(--border);
  }

  .series-head {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--space-2) var(--space-3);
  }

  h3 {
    margin: 0;
    font-size: var(--text-base);
  }

  .unit,
  .better {
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .change,
  .none {
    margin: 0;
    font-size: var(--text-sm);
  }

  .none {
    color: var(--text-muted);
  }
</style>
