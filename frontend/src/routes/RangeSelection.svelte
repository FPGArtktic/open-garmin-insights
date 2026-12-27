<script lang="ts">
  /**
   * What a selected stretch of an activity was: the panel under its charts.
   *
   * The figures come from the server, computed over the stored records, never from the points
   * the charts drew: for a long activity those are bucket means, and a mean of them weighs each
   * bucket alike whatever stretch of time it covered. This component only sends the time range
   * and formats what comes back.
   *
   * Two sliders select the same stretch a drag on a chart does, so the feature works without a
   * mouse, and the summary is announced when it arrives.
   */
  import { getActivityRange, type RangeSummary } from '../lib/api'
  import Button from '../lib/components/Button.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import ProgressBar from '../lib/components/ProgressBar.svelte'
  import StatRow, { type Stat } from '../lib/components/StatRow.svelte'
  import { formatDuration, formatNumber, t } from '../lib/i18n/index.svelte'
  import { formatDistance, formatElevation, formatTemperature } from '../lib/units.svelte'
  import { zoneColour, zoneRange } from '../lib/zones'

  type Range = { start: number; end: number }

  let {
    activityId,
    end,
    selection = $bindable(null),
    rate,
    rateLabel,
    onlaps,
  }: {
    activityId: string
    /** The last record's time, in seconds: where the end slider stops. */
    end: number
    selection?: Range | null
    /** Pace, speed or swim pace, whichever the sport is read in, as the screen formats it. */
    rate: (speed: number | null) => { value: string; unit: string }
    rateLabel: string
    /** Told which laps the stretch shares time with, so the laps table can mark them. */
    onlaps: (lapIndexes: number[]) => void
  } = $props()

  /** How long the sliders wait for the hand to settle before asking the server. */
  const SETTLE_MS = 200

  let summary = $state<RangeSummary | null>(null)
  let failed = $state(false)
  let busy = $state(false)

  const last = $derived(Math.max(1, Math.ceil(end)))
  const startValue = $derived(Math.round(selection?.start ?? 0))
  const endValue = $derived(Math.round(selection?.end ?? last))

  $effect(() => {
    const range = selection
    const id = activityId
    if (!range) {
      summary = null
      failed = false
      busy = false
      onlaps([])
      return
    }
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      busy = true
      try {
        const answer = await getActivityRange(id, range.start, range.end, controller.signal)
        if (controller.signal.aborted) return
        summary = answer
        failed = false
        onlaps(answer.lap_indexes)
      } catch {
        if (controller.signal.aborted) return
        summary = null
        failed = true
        onlaps([])
      } finally {
        if (!controller.signal.aborted) busy = false
      }
    }, SETTLE_MS)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  })

  function moveStart(value: number): void {
    const upper = selection?.end ?? end
    selection = { start: Math.min(value, upper), end: upper }
  }

  function moveEnd(value: number): void {
    const lower = selection?.start ?? 0
    // The end slider is whole seconds; its last step is the last record, not a rounding of it.
    const at = value >= last ? end : value
    selection = { start: lower, end: Math.max(at, lower) }
  }

  function measure(value: { value: string; unit?: string }): string {
    return value.unit ? `${value.value} ${value.unit}` : value.value
  }

  const stats = $derived.by<Stat[]>(() => {
    const s = summary
    if (!s || s.record_count < 2) return []
    const list: Stat[] = []
    const distance = s.distance_m == null ? null : formatDistance(s.distance_m)
    list.push({
      label: t('activity.distance'),
      value: distance?.value ?? '–',
      unit: distance?.unit,
      tone: 'accent',
    })
    list.push({ label: t('activity.movingTime'), value: formatDuration(s.moving_s ?? 0) })
    list.push({ label: t('activity.elapsedTime'), value: formatDuration(s.elapsed_s ?? 0) })
    list.push({ label: rateLabel, ...rate(s.avg_speed_mps) })
    if (s.avg_hr_bpm != null) {
      list.push({
        label: t('activity.avgHeartRate'),
        value: formatNumber(s.avg_hr_bpm),
        unit: t('units.bpm'),
      })
    }
    if (s.avg_cadence_rpm != null) {
      list.push({
        label: t('selection.avgCadence'),
        value: formatNumber(s.avg_cadence_rpm),
        unit: t('units.rpm'),
      })
    }
    if (s.avg_power_w != null) {
      list.push({
        label: t('selection.avgPower'),
        value: formatNumber(s.avg_power_w),
        unit: t('units.watt'),
      })
    }
    if (s.avg_temperature_c != null) {
      list.push({ label: t('selection.avgTemperature'), ...formatTemperature(s.avg_temperature_c) })
    }
    if (s.elevation_gain_m != null) {
      list.push({ label: t('activity.elevationGain'), ...formatElevation(s.elevation_gain_m) })
    }
    if (s.elevation_loss_m != null) {
      list.push({ label: t('selection.elevationLoss'), ...formatElevation(s.elevation_loss_m) })
    }
    if (s.start_altitude_m != null) {
      list.push({ label: t('selection.startAltitude'), ...formatElevation(s.start_altitude_m) })
    }
    if (s.end_altitude_m != null) {
      list.push({ label: t('selection.endAltitude'), ...formatElevation(s.end_altitude_m) })
    }
    return list
  })

  const used = $derived(
    summary?.start_s != null && summary.end_s != null
      ? t('selection.usedValue', {
          start: formatDuration(summary.start_s),
          end: formatDuration(summary.end_s),
        })
      : '',
  )

  const zoneTotal = $derived(
    (summary?.hr_zones ?? []).reduce((sum, zone) => sum + (zone.duration_s ?? 0), 0),
  )

  /** One sentence for a screen reader, sent once the figures have arrived. */
  const announcement = $derived.by(() => {
    const s = summary
    if (!s || s.start_s == null || s.end_s == null) return ''
    if (s.record_count < 2) return t('selection.tooFew', { count: s.record_count })
    return t('selection.announce', {
      start: formatDuration(s.start_s),
      end: formatDuration(s.end_s),
      figures: stats.map((stat) => `${stat.label} ${measure(stat)}`).join(', '),
    })
  })
</script>

<Panel title={t('selection.title')} testid="range-selection" busy={busy}>
  {#snippet actions()}
    {#if selection}
      <Button variant="quiet" onclick={() => (selection = null)}>{t('selection.clear')}</Button>
    {/if}
  {/snippet}

  {#if !selection}
    <p class="hint">{t('selection.hint')}</p>
  {/if}

  <div class="sliders">
    <label>
      <span class="slider-label">{t('selection.start')}</span>
      <input
        type="range"
        min="0"
        max={last}
        step="1"
        value={startValue}
        aria-valuetext={formatDuration(startValue)}
        oninput={(event) => moveStart(Number(event.currentTarget.value))}
        data-testid="selection-start"
      />
      <span class="slider-value">{formatDuration(startValue)}</span>
    </label>
    <label>
      <span class="slider-label">{t('selection.end')}</span>
      <input
        type="range"
        min="0"
        max={last}
        step="1"
        value={endValue}
        aria-valuetext={formatDuration(endValue)}
        oninput={(event) => moveEnd(Number(event.currentTarget.value))}
        data-testid="selection-end"
      />
      <span class="slider-value">{formatDuration(endValue)}</span>
    </label>
  </div>

  {#if selection && failed}
    <p class="note" role="alert">{t('selection.failed')}</p>
  {:else if selection && summary}
    {#if summary.record_count < 2}
      <p class="note" data-testid="selection-too-few">
        {t('selection.tooFew', { count: summary.record_count })}
      </p>
    {:else}
      <p class="used" data-testid="selection-used">
        <span class="used-label">{t('selection.used')}</span>
        <span class="num">{used}</span>
        <span class="records">· {t('selection.records', { count: summary.record_count })}</span>
      </p>
      <div data-testid="selection-stats"><StatRow {stats} /></div>
      <p class="note moving">{t('selection.movingNote')}</p>
      {#if zoneTotal > 0}
        <section class="zones" aria-label={t('selection.zones')}>
          <h3>{t('selection.zones')}</h3>
          {#each summary.hr_zones as zone (zone.zone_index)}
            <ProgressBar
              label="{t('activity.zone')} {zone.zone_index}{zoneRange(zone, t('units.bpm'))}"
              value={zone.duration_s ?? 0}
              target={zoneTotal}
              figures={formatDuration(zone.duration_s ?? 0)}
              colour={zoneColour(zone.zone_index, summary.hr_zones.length)}
            />
          {/each}
        </section>
      {/if}
    {/if}
  {/if}

  <p class="visually-hidden" aria-live="polite" data-testid="selection-announcement">
    {selection ? announcement : ''}
  </p>
</Panel>

<style>
  .hint,
  .note {
    margin: 0 0 var(--space-3);
    max-width: 72ch;
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .moving {
    margin-top: var(--space-3);
  }

  .sliders {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr));
    gap: var(--space-3) var(--space-6);
    margin-bottom: var(--space-4);
  }

  .sliders label {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: var(--space-1) var(--space-3);
    align-items: center;
  }

  .slider-label {
    grid-column: 1 / -1;
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  input[type='range'] {
    width: 100%;
    accent-color: var(--accent);
  }

  .slider-value,
  .num {
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
    font-size: var(--text-sm);
  }

  .used {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    align-items: baseline;
    margin: 0 0 var(--space-3);
  }

  .used-label {
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .records {
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .zones {
    display: grid;
    gap: var(--space-3);
    margin-top: var(--space-4);
  }

  .zones h3 {
    margin: 0;
    font-size: var(--text-sm);
    font-weight: var(--weight-medium);
  }
</style>
