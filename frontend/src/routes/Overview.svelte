<script lang="ts">
  /**
   * The first screen: where things stand, composed from the endpoints the other screens use.
   *
   * Nothing is computed here. Each panel shows one screen's own figures -- the training time per
   * week the Charts screen draws, the newest recovery rows, today's diary, the latest weight --
   * and links to that screen. Each panel loads on its own, so one that fails does not take the
   * others with it. The contents are a decision recorded in ADR 0023.
   *
   * A new installation has none of it, so the screen says that once, and where data comes from.
   */
  import { onMount } from 'svelte'

  import {
    ApiError,
    getChartSeries,
    getDiary,
    getRecovery,
    getWeight,
    listActivities,
    type ActivityPage,
    type ChartSeries,
    type DiaryDay,
    type RecoveryResponse,
    type WeightResponse,
  } from '../lib/api'
  import { chartData, displayUnit, metricColour } from '../lib/charts'
  import Chart from '../lib/components/Chart.svelte'
  import EmptyState from '../lib/components/EmptyState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import StatRow, { type Stat } from '../lib/components/StatRow.svelte'
  import {
    formatDate,
    formatDayMonth,
    formatDuration,
    formatNumber,
    t,
  } from '../lib/i18n/index.svelte'
  import { link } from '../lib/router.svelte'
  import { sportColour, sportLabel } from '../lib/sport'
  import { formatDistance, formatWeight, recorded } from '../lib/units.svelte'

  type Part<T> = { value: T } | { error: string } | null

  const WEEKS = 8

  let activities = $state<Part<ActivityPage>>(null)
  let weeks = $state<Part<ChartSeries>>(null)
  let recovery = $state<Part<RecoveryResponse>>(null)
  let diary = $state<Part<DiaryDay>>(null)
  let weight = $state<Part<WeightResponse>>(null)

  function settle<T>(promise: Promise<T>, into: (part: Part<T>) => void): void {
    promise
      .then((value) => into({ value }))
      .catch((error: unknown) =>
        into({ error: error instanceof ApiError ? error.code : 'unexpected_error' }),
      )
  }

  onMount(() => {
    settle(listActivities({ limit: 5 }), (part) => (activities = part))
    settle(
      getChartSeries({ metric: 'weekly_duration_s', range: WEEKS, sport: null }),
      (part) => (weeks = part),
    )
    settle(getRecovery(7), (part) => (recovery = part))
    settle(getDiary(), (part) => (diary = part))
    settle(getWeight(90), (part) => (weight = part))
  })

  const loaded = <T,>(part: Part<T>): T | null => (part && 'value' in part ? part.value : null)

  /** Every panel answered, and none of them holds anything: a new installation. */
  const nothingYet = $derived.by(() => {
    const a = loaded(activities)
    const r = loaded(recovery)
    const d = loaded(diary)
    const w = loaded(weight)
    if (!a || !r || !d || !w) return false
    return (
      a.total === 0 &&
      !r.sleep &&
      !r.hrv &&
      !r.daily &&
      d.slots.every((slot) => !slot.entries.length) &&
      d.water_ml === 0 &&
      !w.entries.length
    )
  })

  const recoveryStats = $derived.by((): Stat[] => {
    const r = loaded(recovery)
    if (!r) return []
    const stats: Stat[] = []
    if (r.sleep?.duration_s != null) {
      stats.push({
        label: t('overview.sleepOn', { day: formatDayMonth(r.sleep.day) }),
        value: formatNumber(r.sleep.duration_s / 3600, 1),
        unit: t('units.hours'),
      })
    }
    if (r.hrv?.last_night_avg_ms != null) {
      stats.push({
        label: t('overview.hrvOn', { day: formatDayMonth(r.hrv.day) }),
        value: formatNumber(r.hrv.last_night_avg_ms),
        unit: t('units.ms'),
      })
    }
    if (r.daily?.resting_hr_bpm != null) {
      stats.push({
        label: t('overview.restingOn', { day: formatDayMonth(r.daily.day) }),
        value: formatNumber(r.daily.resting_hr_bpm),
        unit: t('units.bpm'),
      })
    }
    return stats
  })

  const todayStats = $derived.by((): Stat[] => {
    const d = loaded(diary)
    const stats: Stat[] = []
    if (d) {
      const eaten = d.slots.some((slot) => slot.entries.length)
      stats.push({
        label: d.target
          ? t('overview.eatenOfTarget', { target: formatNumber(d.target.kcal) })
          : t('overview.eaten'),
        value: eaten ? formatNumber(d.totals.kcal) : '–',
        unit: t('units.kcal'),
        tone: 'accent',
      })
      stats.push({
        label: t('overview.water'),
        value: formatNumber(d.water_ml),
        unit: t('units.ml'),
      })
    }
    const w = loaded(weight)
    // The newest day, whatever order the log is sent in: it is newest first today, and a stat
    // labelled with its own date must not depend on that staying so.
    const latest = w?.entries.reduce<(typeof w.entries)[number] | undefined>(
      (newest, entry) => (!newest || entry.day > newest.day ? entry : newest),
      undefined,
    )
    if (latest) {
      const shown = formatWeight(latest.kg)
      stats.push({
        label: t('overview.weightOn', { day: formatDayMonth(latest.day) }),
        value: shown.value,
        unit: shown.unit,
      })
    }
    return stats
  })

  const weeksChart = $derived.by(() => {
    const series = loaded(weeks)
    if (!series || !series.points.some((point) => (point.value ?? 0) > 0)) return null
    return { series, data: chartData(series) }
  })
</script>

<div class="screen">
  {#if nothingYet}
    <Panel title={t('nav.overview')}>
      <EmptyState
        title={t('overview.emptyTitle')}
        body={t('overview.emptyBody')}
        testid="overview-empty"
      >
        {#snippet action()}
          <a class="go" href="/data" use:link data-testid="overview-data-link">
            {t('overview.openData')}
          </a>
        {/snippet}
      </EmptyState>
    </Panel>
  {:else}
    <div class="grid">
      <Panel
        title={t('overview.weeksTitle', { count: WEEKS })}
        description={t('overview.weeksUnit', { unit: displayUnit('weekly_duration_s') })}
        testid="overview-weeks"
      >
        {#snippet actions()}
          <a class="go" href="/charts" use:link>{t('nav.charts')}</a>
        {/snippet}
        {#if !weeks}
          <LoadingState label={t('state.loading')} rows={3} />
        {:else if 'error' in weeks}
          <p class="error" role="alert">{t(`error.${weeks.error}`)}</p>
        {:else if !weeksChart}
          <p class="note">{t('overview.noTraining', { count: WEEKS })}</p>
        {:else}
          <Chart
            label={t('charts.metric.weekly_duration_s')}
            unit={displayUnit('weekly_duration_s')}
            x={weeksChart.data.x}
            y={weeksChart.data.y}
            xFormat={weeksChart.data.xFormat}
            xLabel={t('charts.weekOf')}
            xIncrs={weeksChart.data.xIncrs}
            xPad={weeksChart.data.xPad}
            marks="bars"
            colour={metricColour('weekly_duration_s', null)}
            height={160}
            caption={false}
          />
          <p class="note">{t('charts.weekRunning')}</p>
        {/if}
      </Panel>

      <Panel title={t('overview.recentTitle')} testid="overview-recent">
        {#snippet actions()}
          <a class="go" href="/activities" use:link>{t('overview.openActivities')}</a>
        {/snippet}
        {#if !activities}
          <LoadingState label={t('state.loading')} rows={3} />
        {:else if 'error' in activities}
          <p class="error" role="alert">{t(`error.${activities.error}`)}</p>
        {:else if !activities.value.items.length}
          <p class="note">{t('overview.noActivities')}</p>
        {:else}
          <ul class="recent">
            {#each activities.value.items as item (item.activity_id)}
              {@const distance = recorded(item.distance_m)}
              <li>
                <a
                  href={`/activities/${encodeURIComponent(item.activity_id)}`}
                  use:link
                  data-testid="overview-activity"
                >
                  <span
                    class="swatch"
                    style:background={sportColour(item.sport, item.sub_sport)}
                    aria-hidden="true"
                  ></span>
                  <span class="what">{item.name || sportLabel(item.sport, item.sub_sport)}</span>
                  <span class="when">{formatDate(item.local_date)}</span>
                  <span class="figure">
                    {item.duration_s == null ? '–' : formatDuration(item.duration_s)}
                  </span>
                  <span class="figure">
                    {#if distance != null}
                      {formatDistance(distance).value}
                      {formatDistance(distance).unit}
                    {:else}
                      –
                    {/if}
                  </span>
                </a>
              </li>
            {/each}
          </ul>
        {/if}
      </Panel>

      <Panel title={t('overview.recoveryTitle')} testid="overview-recovery">
        {#snippet actions()}
          <a class="go" href="/recovery" use:link>{t('nav.recovery')}</a>
        {/snippet}
        {#if !recovery}
          <LoadingState label={t('state.loading')} rows={2} />
        {:else if 'error' in recovery}
          <p class="error" role="alert">{t(`error.${recovery.error}`)}</p>
        {:else if !recoveryStats.length}
          <p class="note">{t('overview.noRecovery')}</p>
        {:else}
          <StatRow stats={recoveryStats} />
        {/if}
      </Panel>

      <Panel title={t('overview.todayTitle')} testid="overview-today">
        {#snippet actions()}
          <a class="go" href="/nutrition" use:link>{t('nav.nutrition')}</a>
        {/snippet}
        {#if !diary || !weight}
          <LoadingState label={t('state.loading')} rows={2} />
        {:else if 'error' in diary}
          <p class="error" role="alert">{t(`error.${diary.error}`)}</p>
        {:else}
          <StatRow stats={todayStats} />
          {#if diary.value.totals.estimated_kcal > 0}
            <p class="note">
              {t('overview.estimated', { kcal: formatNumber(diary.value.totals.estimated_kcal) })}
            </p>
          {/if}
        {/if}
      </Panel>
    </div>
  {/if}
</div>

<style>
  .screen {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }

  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 30rem), 1fr));
    gap: var(--space-4);
    align-items: start;
  }

  .note {
    margin: var(--space-2) 0 0;
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .error {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--danger);
  }

  .go {
    font-size: var(--text-sm);
    color: var(--accent);
  }

  .recent {
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .recent a {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto auto auto;
    align-items: center;
    gap: var(--space-3);
    padding: var(--space-2) 0;
    color: var(--text);
    text-decoration: none;
    border-bottom: var(--border-width) solid var(--border);
  }

  .recent li:last-child a {
    border-bottom: 0;
  }

  .recent a:hover .what {
    text-decoration: underline;
  }

  .swatch {
    width: var(--space-2);
    height: var(--space-2);
    border-radius: var(--radius-full);
  }

  .what {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .when,
  .figure {
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    color: var(--text-muted);
    font-variant-numeric: tabular-nums;
    text-align: right;
  }
</style>
