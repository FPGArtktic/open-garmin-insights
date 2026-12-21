<script lang="ts">
  /**
   * Sleep, heart-rate variability, resting pulse and stress: the newest day of each, then the
   * trends.
   *
   * Three streams, read separately rather than as one day. Sleep arrives in the morning and the
   * all-day figures fill up as the day goes on, so insisting on a shared date would blank the
   * whole screen whenever one stream is a day behind -- which, with three streams, is most days.
   */
  import { getMeta, getRecovery, type RecoveryResponse, type RecoveryTrend } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import Chart from '../lib/components/Chart.svelte'
  import EmptyState from '../lib/components/EmptyState.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import StatRow, { type Stat } from '../lib/components/StatRow.svelte'
  import {
    formatDate,
    formatDayMonth,
    formatDuration,
    formatNumber,
    t,
  } from '../lib/i18n/index.svelte'
  import { formatDistance } from '../lib/units.svelte'

  const WINDOWS = [30, 90, 365]

  let days = $state(90)
  let data = $state<RecoveryResponse | null>(null)
  let offline = $state(false)
  let failure = $state<string | null>(null)

  $effect(() => {
    const window = days
    let cancelled = false
    void (async () => {
      failure = null
      // The old window stays on screen while the new one loads. Clearing it unmounts the select
      // the reader has just used, which takes the focus with it, and replaces a screenful of
      // figures with a skeleton for the sake of a request that is over in milliseconds.
      reloading = hasLoaded
      try {
        // Two requests, one round trip: the mode decides one sentence on this screen, and asking
        // for it after the figures have arrived would move the text under the reader's eye.
        const [meta, recovery] = await Promise.all([getMeta(), getRecovery(window)])
        if (cancelled) return
        offline = meta.offline
        data = recovery
        hasLoaded = true
        reloading = false
      } catch (error) {
        if (!cancelled) {
          failure = error instanceof Error ? error.message : 'error'
          reloading = false
        }
      }
    })()
    return () => {
      cancelled = true
    }
  })

  const windowOptions = $derived(
    WINDOWS.map((value) => ({ value: String(value), label: t('recovery.windowDays', { count: value }) })),
  )

  /** A figure, or an en dash. Absent is absent: nothing here invents a zero for a missing night. */
  function figure(value: number | null, format: (value: number) => string): string {
    return value == null ? '–' : format(value)
  }

  const whole = (value: number) => formatNumber(value)
  const oneDecimal = (value: number) => formatNumber(value, 1)

  const sleepStats = $derived<Stat[]>(
    !data?.sleep
      ? []
      : [
          { label: t('recovery.asleep'), value: figure(data.sleep.duration_s, formatDuration) },
          { label: t('recovery.score'), value: figure(data.sleep.sleep_score, whole) },
          {
            label: t('recovery.avgHr'),
            value: figure(data.sleep.avg_hr_bpm, whole),
            unit: data.sleep.avg_hr_bpm == null ? undefined : t('units.bpm'),
          },
          {
            label: t('recovery.respiration'),
            value: figure(data.sleep.avg_respiration_brpm, oneDecimal),
            unit: data.sleep.avg_respiration_brpm == null ? undefined : t('units.brpm'),
          },
          {
            label: t('recovery.spo2'),
            value: figure(data.sleep.avg_spo2_pct, oneDecimal),
            unit: data.sleep.avg_spo2_pct == null ? undefined : '%',
          },
          { label: t('recovery.restless'), value: figure(data.sleep.restless_count, whole) },
        ],
  )

  /** The night as one bar. Only the stages the night actually recorded take a share. */
  const stages = $derived(
    !data?.sleep
      ? []
      : (
          [
            ['deep', data.sleep.deep_s, 'var(--sleep-deep)'],
            ['light', data.sleep.light_s, 'var(--sleep-light)'],
            ['rem', data.sleep.rem_s, 'var(--sleep-rem)'],
            ['awake', data.sleep.awake_s, 'var(--sleep-awake)'],
          ] as const
        )
          .filter(([, seconds]) => seconds != null && seconds > 0)
          .map(([name, seconds, colour]) => ({
            name,
            label: t(`recovery.${name}`),
            seconds: seconds as number,
            colour,
          })),
  )

  const stageTotal = $derived(stages.reduce((sum, stage) => sum + stage.seconds, 0))

  const hrvStats = $derived<Stat[]>(
    !data?.hrv
      ? []
      : [
          {
            label: t('recovery.hrvLastNight'),
            value: figure(data.hrv.last_night_avg_ms, whole),
            unit: data.hrv.last_night_avg_ms == null ? undefined : t('units.ms'),
          },
          {
            label: t('recovery.hrvWeekly'),
            value: figure(data.hrv.weekly_avg_ms, whole),
            unit: data.hrv.weekly_avg_ms == null ? undefined : t('units.ms'),
          },
          {
            label: t('recovery.hrvBaseline'),
            value:
              data.hrv.baseline_low_ms == null || data.hrv.baseline_high_ms == null
                ? '–'
                : `${whole(data.hrv.baseline_low_ms)}–${whole(data.hrv.baseline_high_ms)}`,
            unit:
              data.hrv.baseline_low_ms == null || data.hrv.baseline_high_ms == null
                ? undefined
                : t('units.ms'),
          },
        ],
  )

  /**
   * The source's own word for the night, translated where it is a word we know.
   *
   * An unknown code is shown as it came rather than hidden: it is what the watch said, and a
   * blank where a status was recorded would be a worse answer than an unfamiliar word.
   */
  function statusLabel(status: string): string {
    const key = `recovery.status${status.charAt(0).toUpperCase()}${status.slice(1)}`
    const translated = t(key)
    return translated === key ? status : translated
  }

  const dayStats = $derived<Stat[]>(
    !data?.daily
      ? []
      : [
          {
            label: t('recovery.restingHr'),
            value: figure(data.daily.resting_hr_bpm, whole),
            unit: data.daily.resting_hr_bpm == null ? undefined : t('units.bpm'),
            tone: 'accent',
          },
          {
            label: t('recovery.lowestHr'),
            value: figure(data.daily.min_hr_bpm, whole),
            unit: data.daily.min_hr_bpm == null ? undefined : t('units.bpm'),
          },
          {
            label: t('recovery.highestHr'),
            value: figure(data.daily.max_hr_bpm, whole),
            unit: data.daily.max_hr_bpm == null ? undefined : t('units.bpm'),
          },
          { label: t('recovery.avgStress'), value: figure(data.daily.avg_stress, whole) },
          { label: t('recovery.maxStress'), value: figure(data.daily.max_stress, whole) },
          {
            label: t('recovery.energyReserve'),
            value:
              data.daily.body_battery_min == null || data.daily.body_battery_max == null
                ? '–'
                : `${whole(data.daily.body_battery_min)}–${whole(data.daily.body_battery_max)}`,
          },
          { label: t('recovery.steps'), value: figure(data.daily.steps, whole) },
          // Two figures, not one. Doubling the vigorous minutes before adding them is the usual
          // convention, but it is a convention: it is in no API response, in no export and in no
          // MCP result, so a total computed here would be a number only this screen believes.
          // The two are what the watch recorded, so the two are what is shown.
          {
            label: t('recovery.moderateMinutes'),
            value: figure(data.daily.intensity_minutes_moderate, whole),
          },
          {
            label: t('recovery.vigorousMinutes'),
            value: figure(data.daily.intensity_minutes_vigorous, whole),
          },
        ],
  )

  const distance = $derived(
    data?.daily?.distance_m == null ? null : formatDistance(data.daily.distance_m),
  )

  /* ---------------------------------------------------------------- */
  /* Trends                                                            */
  /* ---------------------------------------------------------------- */

  /** A tick is a whole day, or a week, or a month: never half of one, which formats as a repeat. */
  const DAY_STEPS = [1, 2, 5, 7, 14, 28, 91, 182, 365]

  const COLOURS: Record<string, string> = {
    sleep_duration_s: 'var(--metric-sleep)',
    sleep_score: 'var(--metric-sleep)',
    hrv_last_night_ms: 'var(--metric-hrv)',
    resting_hr_bpm: 'var(--metric-heart-rate)',
    avg_stress: 'var(--metric-stress)',
  }

  /** The chart's x axis is a day number counted from the first measured day, not a duration. */
  let reloading = $state(false)

  /**
   * Whether a window has already been drawn.
   *
   * A plain variable, deliberately. Reading `$state` inside the effect below makes it a
   * dependency, and the effect writes `data` at the end, so a tracked read of `data` would make
   * the effect re-run itself: measured at 118 requests in two seconds, against a budget that
   * says no polling and near-zero idle cost. Nothing on the screen flickered, so no assertion
   * objected -- the only visible sign was the server and the tab spinning.
   */
  let hasLoaded = false

  // The three streams, and not the trends. A trend with no rows inside the chosen window says
  // so itself; it does not mean the data has no source, and this sentence above panels full of
  // figures would be false.
  const somethingIsMissing = $derived(
    data ? !data.sleep || !data.hrv || !data.daily : false,
  )

  function chartOf(trend: RecoveryTrend) {
    const zero = trend.points.length ? Date.parse(trend.points[0]!.day) : 0
    const dayOf = (iso: string) => Math.round((Date.parse(iso) - zero) / 86_400_000)
    const x = trend.points.map((point) => dayOf(point.day))
    const fitted = trend.trend
    return {
      x,
      y: trend.points.map((point) => point.value),
      // The fit is its own series, evaluated at the same days. `first_value` is the fitted value
      // on day zero, so the drawn line is exactly the one the figure below the chart describes.
      // Below the minimum number of comparable days there is no fit and therefore no line, which
      // is the point: the reader sees the measurements and no claim drawn through them.
      fit: fitted ? x.map((day) => fitted.first_value + fitted.slope_per_day * day) : undefined,
      /** A tick is a day offset, shown as the day and month it stands for. */
      xFormat: (value: number) => formatDayMonth(new Date(zero + value * 86_400_000)),
    }
  }

  const HOUR_S = 3600

  /**
   * A night on an axis is read in hours, not in `h:mm:ss`.
   *
   * Two reasons, both measured on this screen: the full form is wide enough that the axis clipped
   * it to `:30:00`, and a trend is read as "about seven and a half hours", never to the second.
   */
  function trendFormat(trend: RecoveryTrend): (value: number) => string {
    if (trend.metric !== 'sleep_duration_s') return whole
    // Enough decimals that two neighbouring ticks cannot print the same label, and no more.
    // Five nights of nearly equal sleep span a few minutes, and at one decimal that axis reads
    // "7.5, 7.5, 7.6", which is not a scale; forty nights span half an hour and one decimal is
    // exactly right, so the test is the gap between ticks -- about a third of the span, since
    // the axis draws three or four of them -- rather than the span itself. A flat series keeps
    // one decimal: uPlot widens a zero span on its own.
    const hours = trend.points.map((point) => point.value / HOUR_S)
    const span = hours.length ? Math.max(...hours) - Math.min(...hours) : 0
    const gap = span / 3
    const decimals = span === 0 || gap >= 0.1 ? 1 : gap >= 0.01 ? 2 : 3
    return (value: number) => formatNumber(value / HOUR_S, decimals)
  }

  function trendUnit(trend: RecoveryTrend): string {
    if (trend.metric === 'sleep_duration_s') return t('units.hours')
    if (trend.unit === 'ms') return t('units.ms')
    if (trend.unit === 'bpm') return t('units.bpm')
    return trend.unit
  }

  /**
   * The signed change, across the days actually measured. The sign carries the news.
   *
   * `span_days`, never `window_days`: a 90-day window over forty days of rows spans 39, and
   * labelling the change "over 90 days" overstated it by more than twice.
   *
   * A night's change is given in minutes. `formatDuration` would render 2340 s as "39:00",
   * which reads as thirty-nine hours.
   */
  function changeLabel(trend: RecoveryTrend): string {
    if (!trend.trend) return ''
    const change = trend.trend.change_over_span
    const sign = change < 0 ? '−' : '+'
    const formatted =
      trend.metric === 'sleep_duration_s'
        ? `${sign}${formatNumber(Math.abs(change) / 60, 0)} ${t('units.minutes')}`
        : `${sign}${formatNumber(Math.abs(change), 1)} ${trendUnit(trend)}`.trim()
    return t('recovery.changeOverSpan', { change: formatted, count: trend.trend.span_days })
  }
</script>

<div class="screen">
  {#if failure}
    <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
  {:else if !data}
    <LoadingState label={t('state.loading')} rows={6} />
  {:else}
    {#if somethingIsMissing}
      <!--
        Said once, for the whole screen. Three panels and five trend sections can all be empty at
        the same time on a new installation, and the sentence repeated in each of the eight reads
        as a malfunction rather than as an explanation.
      -->
      <p class="wherefrom" data-testid="recovery-wherefrom">
        {offline ? t('recovery.whereFromOffline') : t('recovery.whereFrom')}
      </p>
    {/if}

    <Panel title={t('recovery.lastNight')} testid="recovery-sleep">
      {#snippet actions()}
        {#if data?.sleep}
          <Badge>{t('recovery.measuredOn', { date: formatDate(data.sleep.day) })}</Badge>
        {/if}
      {/snippet}

      {#if !data.sleep}
        <EmptyState testid="recovery-no-sleep" title={t('recovery.noNights')} />
      {:else}
        <StatRow stats={sleepStats} />
        {#if stages.length}
          <h3 class="stages-heading">{t('recovery.stages')}</h3>
          <div
            class="stages"
            data-testid="recovery-stages"
            role="img"
            aria-label={stages
              .map((stage) => `${stage.label}: ${formatDuration(stage.seconds)}`)
              .join(', ')}
          >
            {#each stages as stage (stage.name)}
              <span
                class="stage"
                style:flex-grow={stage.seconds / stageTotal}
                style:background={stage.colour}
              ></span>
            {/each}
          </div>
          <ul class="legend">
            {#each stages as stage (stage.name)}
              <li>
                <span class="swatch" style:background={stage.colour}></span>
                <span class="legend-label">{stage.label}</span>
                <span class="legend-value">{formatDuration(stage.seconds)}</span>
              </li>
            {/each}
          </ul>
        {/if}
      {/if}
    </Panel>

    <Panel title={t('recovery.variability')} testid="recovery-hrv">
      {#snippet actions()}
        {#if data?.hrv?.status}
          <Badge>{statusLabel(data.hrv.status)}</Badge>
        {/if}
      {/snippet}

      {#if !data.hrv}
        <EmptyState testid="recovery-no-hrv" title={t('recovery.noVariability')} />
      {:else}
        <StatRow stats={hrvStats} />
      {/if}
    </Panel>

    <Panel title={t('recovery.theDay')} testid="recovery-day">
      {#snippet actions()}
        {#if data?.daily}
          <Badge>{t('recovery.measuredOn', { date: formatDate(data.daily.day) })}</Badge>
        {/if}
      {/snippet}

      {#if !data.daily}
        <EmptyState testid="recovery-no-day" title={t('recovery.noDays')} />
      {:else}
        <StatRow stats={dayStats} />
        {#if distance}
          <p class="aside">{distance.value} {distance.unit}</p>
        {/if}
      {/if}
    </Panel>

    <Panel title={t('recovery.trends')} testid="recovery-trends" busy={reloading}>
      {#snippet actions()}
        <div class="window">
          <SelectField
            testid="recovery-window"
            label={t('recovery.window')}
            value={String(days)}
            options={windowOptions}
            onchange={(value: string) => (days = Number(value))}
          />
        </div>
      {/snippet}

      {#each data.trends as trend (trend.metric)}
        {@const chart = chartOf(trend)}
        <section class="trend" data-testid="recovery-trend-{trend.metric}">
          <header class="trend-head">
            <h3>{t(`recovery.metric.${trend.metric}`)}</h3>
            {#if trendUnit(trend)}<span class="unit">{trendUnit(trend)}</span>{/if}
            <span class="count" data-testid="recovery-days-{trend.metric}">
              {t('recovery.daysMeasured', { count: trend.days_with_data })}
            </span>
            {#if trend.better}
              <span class="better">
                {trend.better === 'lower'
                  ? t('recovery.lowerIsBetter')
                  : t('recovery.higherIsBetter')}
              </span>
            {/if}
          </header>

          {#if !trend.points.length}
            <p class="none">{t('recovery.noDaysMeasured')}</p>
          {:else}
            <Chart
              label={t(`recovery.metric.${trend.metric}`)}
              unit={trendUnit(trend)}
              x={chart.x}
              y={chart.y}
              xFormat={chart.xFormat}
              xLabel={t('activity.date')}
              marks="points"
              xIncrs={DAY_STEPS}
              fit={chart.fit}
              fitLabel={t('recovery.fittedLine')}
              colour={COLOURS[trend.metric] ?? 'var(--sport-other)'}
              format={trendFormat(trend)}
              height={150}
              caption={false}
            />
            {#if trend.trend}
              <p class="change" data-testid="recovery-change-{trend.metric}">
                {changeLabel(trend)}
              </p>
            {:else}
                <p class="none" data-testid="recovery-needmore-{trend.metric}">
                {t('recovery.needMore', { count: trend.days_needed })}
              </p>
            {/if}
          {/if}
        </section>
      {/each}
    </Panel>
  {/if}
</div>

<style>
  .screen {
    display: grid;
    gap: var(--space-4);
  }

  .stages-heading {
    margin: var(--space-5) 0 var(--space-2);
    font-size: var(--text-sm);
    font-weight: 600;
    color: var(--text-muted);
  }

  /* The night as one bar: each stage takes the share of the night it occupied. */
  .stages {
    display: flex;
    height: var(--space-3);
    overflow: hidden;
    border-radius: var(--radius);
  }

  .stage {
    flex-basis: 0;
    min-width: 2px;
  }

  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2) var(--space-5);
    margin: var(--space-3) 0 0;
    padding: 0;
    list-style: none;
    font-size: var(--text-sm);
  }

  .legend li {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }

  .swatch {
    width: var(--space-3);
    height: var(--space-3);
    border-radius: var(--radius-sm);
  }

  .legend-label {
    color: var(--text-muted);
  }

  .legend-value {
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
  }

  .aside {
    margin: var(--space-3) 0 0;
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .window {
    min-width: 9rem;
  }

  .trend + .trend {
    margin-top: var(--space-5);
    padding-top: var(--space-5);
    border-top: var(--border-width) solid var(--border);
  }

  .trend-head {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--space-2) var(--space-4);
    margin-bottom: var(--space-2);
  }

  .trend-head h3 {
    margin: 0;
    font-size: var(--text-base);
    font-weight: 600;
  }

  .count,
  .better,
  .trend-head .unit {
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .trend-head .unit {
    font-family: var(--font-mono);
    margin-left: calc(var(--space-4) * -1 + var(--space-2));
  }

  .count {
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
  }

  .change {
    margin: var(--space-2) 0 0;
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    font-variant-numeric: tabular-nums;
  }

  .wherefrom {
    margin: 0 0 var(--space-4);
    max-width: 68ch;
    color: var(--text-muted);
    font-size: var(--text-sm);
    line-height: 1.5;
  }

  .none {
    margin: var(--space-2) 0 0;
    font-size: var(--text-sm);
    color: var(--text-muted);
  }
</style>
