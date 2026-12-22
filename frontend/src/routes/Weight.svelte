<script lang="ts">
  /**
   * The body-weight log: what was recorded, where it is going, and a field to add to it.
   *
   * One table keyed on `(day, source)`, so a day can hold more than one figure. The server
   * settles which one the day *is* -- the athlete's own first -- and sends the rest under
   * `others`, so this screen reports a choice rather than making one.
   *
   * Kilograms arrive and kilograms are sent. Pounds exist here and nowhere else.
   */
  import {
    ApiError,
    getWeight,
    logWeight,
    removeWeight,
    type WeightEntry,
    type WeightResponse,
  } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import Chart from '../lib/components/Chart.svelte'
  import ConfirmDialog from '../lib/components/ConfirmDialog.svelte'
  import DataTable, { type Column, type Row } from '../lib/components/DataTable.svelte'
  import EmptyState from '../lib/components/EmptyState.svelte'
  import Icon from '../lib/components/Icon.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import {
    formatDate,
    formatDayMonth,
    formatNumber,
    parseNumber,
    t,
  } from '../lib/i18n/index.svelte'
  import {
    fromDisplayWeight,
    toDisplayWeight,
    weightUnit,
  } from '../lib/units.svelte'

  const WINDOWS = [30, 90, 365]

  /** A tick is a whole day, or a week, or a month: never half of one, which formats as a repeat. */
  const DAY_STEPS = [1, 2, 5, 7, 14, 28, 91, 182, 365]

  let days = $state(90)
  let data = $state<WeightResponse | null>(null)
  let failure = $state<string | null>(null)
  let reloading = $state(false)

  /**
   * Whether a window has already been drawn. A plain variable, deliberately.
   *
   * Reading `$state` inside the effect below makes it a dependency, and the effect writes `data`
   * at the end, so a tracked read would make the effect re-run itself. That was measured on the
   * Recovery screen at 118 requests in two seconds, with nothing visible on screen to object.
   */
  let hasLoaded = false

  /* -- the form ------------------------------------------------------ */

  /**
   * The day the entry is for, as the server's own calendar sees it.
   *
   * Empty until the first answer arrives, then the athlete's today. **Never the browser's
   * date**: that is the computer's day, which is a different one from the athlete's for anyone
   * whose machine sits in another zone, and a weight saved against the wrong date is a weight
   * the log then shows on a day the athlete did not weigh themselves.
   */
  let day = $state('')
  let typed = $state('')
  let fat = $state('')
  let saving = $state(false)
  let saveFailure = $state<string | null>(null)
  let saved = $state(false)

  let confirming = $state(false)
  let removingDay = $state('')
  let removalFailure = $state<string | null>(null)

  $effect(() => {
    const window = days
    let cancelled = false
    void (async () => {
      failure = null
      // The old window stays on screen while the new one loads: clearing it unmounts the select
      // the reader has just used, which takes the focus with it.
      reloading = hasLoaded
      try {
        const answer = await getWeight(window)
        if (cancelled) return
        data = answer
        hasLoaded = true
        reloading = false
        // Today, as the server counts it, and only on the first answer: changing the window
        // must not throw away a day the reader has already stepped back to.
        if (!day) day = answer.today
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
    WINDOWS.map((value) => ({
      value: String(value),
      label: t('weight.windowDays', { count: value }),
    })),
  )

  const unit = $derived(weightUnit())

  /** What the user typed, in the unit they typed it in. `NaN` while the field is empty. */
  const typedValue = $derived(parseNumber(typed))
  const typedFat = $derived(parseNumber(fat))

  /**
   * Whether Save can do anything yet.
   *
   * The bounds are the display unit's view of the column's own: above 0 and below 500 kg, which
   * imperial reads as below 1102 lb. Checked here so the button is simply unavailable rather
   * than producing an error message for an empty field -- the server checks the same thing, and
   * it is the server's answer that is shown when one gets through.
   */
  const canSave = $derived(
    !saving &&
      day !== '' &&
      Number.isFinite(typedValue) &&
      fromDisplayWeight(typedValue) > 0 &&
      fromDisplayWeight(typedValue) < 500 &&
      (fat.trim() === '' || (Number.isFinite(typedFat) && typedFat >= 0 && typedFat <= 100)),
  )

  /**
   * A day back or forward, and never past the server's today.
   *
   * Counted in UTC milliseconds rather than by mutating a local `Date`, so a step across a
   * daylight-saving boundary does not land on the same day twice -- which is what adding 24
   * hours to a local date does on the night a clock goes back.
   */
  function shiftDay(by: number) {
    if (!day || !data) return
    const moved = new Date(Date.parse(day) + by * 86_400_000).toISOString().slice(0, 10)
    day = moved > data.today ? data.today : moved
    saved = false
    saveFailure = null
  }

  async function save() {
    if (!canSave) return
    saving = true
    saveFailure = null
    saved = false
    try {
      await logWeight({
        day,
        // The exact factor and no rounding: 165 lb is 74.84274 kg, and a figure rounded on its
        // way in comes back as 164.9, so a pound-reading athlete would watch their own weight
        // drift a little every time they saved it.
        kg: fromDisplayWeight(typedValue),
        body_fat_pct: fat.trim() === '' ? null : typedFat,
      })
      typed = ''
      fat = ''
      saved = true
      await reload()
    } catch (error) {
      saveFailure = error instanceof ApiError ? error.code : 'error'
    } finally {
      saving = false
    }
  }

  function askToRemove(entryDay: string) {
    removingDay = entryDay
    removalFailure = null
    confirming = true
  }

  async function confirmRemoval() {
    try {
      await removeWeight(removingDay)
      confirming = false
      await reload()
    } catch (error) {
      removalFailure = error instanceof ApiError ? error.code : 'error'
    }
  }

  async function reload() {
    try {
      data = await getWeight(days)
    } catch (error) {
      failure = error instanceof Error ? error.message : 'error'
    }
  }

  /* -- the table ----------------------------------------------------- */

  function sourceLabel(source: WeightEntry['source']): string {
    return source === 'manual'
      ? t('weight.sourceManual')
      : source === 'garmin'
        ? t('weight.sourceGarmin')
        : t('weight.sourceFit')
  }

  /** A figure in the display unit, or an en dash. Absent is absent: no zero is invented. */
  function show(kg: number | null, decimals = 1): string {
    return kg == null ? '–' : formatNumber(toDisplayWeight(kg), decimals)
  }

  const columns = $derived<Column[]>([
    { key: 'day', label: t('weight.day') },
    { key: 'kg', label: `${t('weight.weight')} (${unit})`, numeric: true, sub: 'others' },
    { key: 'fat', label: `${t('weight.bodyFat')} (%)`, numeric: true },
    { key: 'muscle', label: `${t('weight.muscle')} (${unit})`, numeric: true },
    { key: 'bmi', label: t('weight.bmi'), numeric: true },
    { key: 'source', label: t('weight.source') },
  ])

  /**
   * The most rows the table draws at once.
   *
   * The performance budget virtualises a table above two hundred rows, and a 365-day window
   * over a daily weigh-in is 366 of them. Rather than add a virtualised table for the one
   * screen that could reach the limit, the log shows the newest two hundred and says how many
   * the window holds -- and the chart above still draws every one of them, so nothing is
   * hidden from the trend, only from the list.
   */
  const MOST_ROWS = 200

  const rows = $derived<Row[]>(
    (data?.entries ?? []).slice(0, MOST_ROWS).map((entry) => ({
      day: formatDate(entry.day),
      kg: show(entry.kg),
      // What the day's other sources recorded, under the figure that won, so choosing one hides
      // nothing. A column of its own would be empty on nearly every row.
      others: entry.others.length
        ? t('weight.alsoRecorded', {
            figures: entry.others
              .map((other) => `${sourceLabel(other.source)} ${show(other.kg)} ${unit}`)
              .join(', '),
          })
        : '',
      fat: entry.body_fat_pct == null ? '–' : formatNumber(entry.body_fat_pct, 1),
      muscle: show(entry.muscle_mass_kg),
      bmi: entry.bmi == null ? '–' : formatNumber(entry.bmi, 1),
      source: sourceLabel(entry.source),
      // Not rendered: carried so the action column knows which day it is acting on, and whether
      // the row is this application's to act on at all.
      isoDay: entry.day,
      editable: entry.editable ? 'yes' : '',
    })),
  )

  /* -- the trend ----------------------------------------------------- */

  const anythingIsEditable = $derived((data?.entries ?? []).some((entry) => entry.editable))

  const chart = $derived.by(() => {
    const points = data?.trend.points ?? []
    const zero = points.length ? Date.parse(points[0]!.day) : 0
    const x = points.map((point) => Math.round((Date.parse(point.day) - zero) / 86_400_000))
    const fitted = data?.trend.trend
    return {
      x,
      y: points.map((point) => toDisplayWeight(point.value)),
      // The fit is its own series, evaluated at the same days, so the drawn line is exactly the
      // one the figure below the chart describes. Below the minimum there is no fit and
      // therefore no line: the reader sees the measurements and no claim drawn through them.
      fit: fitted
        ? x.map((offset) => toDisplayWeight(fitted.first_value + fitted.slope_per_day * offset))
        : undefined,
      xFormat: (value: number) => formatDayMonth(new Date(zero + value * 86_400_000)),
    }
  })

  /**
   * The signed change, across the days actually measured.
   *
   * `span_days`, never `window_days`: a 90-day window over forty days of rows spans 39, and
   * labelling the change "over 90 days" would overstate it by more than twice.
   */
  const changeLabel = $derived.by(() => {
    const fitted = data?.trend.trend
    if (!fitted) return ''
    const change = toDisplayWeight(fitted.change_over_span)
    const sign = change < 0 ? '−' : '+'
    return t('weight.changeOverSpan', {
      change: `${sign}${formatNumber(Math.abs(change), 1)} ${unit}`,
      count: fitted.span_days,
    })
  })
</script>

<div class="screen">
  {#if failure}
    <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
  {:else if !data}
    <LoadingState label={t('state.loading')} rows={5} />
  {:else}
    <Panel title={t('weight.add')} testid="weight-form">
      <!--
        A group with a name, because the two arrows and the date between them are one control.
        Without it the arrows are announced as "previous day" and "next day" with nothing
        saying what they step, and the date itself is read as loose text in a form.

        It sits on a row of its own rather than in the field grid below, exactly as the
        nutrition diary's day stepper does. Measured at a 768 px viewport: inside the grid its
        content needed 215 px in a box 184 px wide, so the arrows and the date spilled out of
        their own cell. That is a defect of this control; what made the *page* scroll sideways
        was the screen being a grid, which the comment on `.screen` records.
      -->
      <div class="pick" role="group" aria-labelledby="weight-day-label">
        <span class="field-label" id="weight-day-label">{t('weight.day')}</span>
        <div class="move">
          <Button
            variant="quiet"
            data-testid="weight-day-back"
            aria-label={t('nutrition.previousDay')}
            onclick={() => shiftDay(-1)}
          >
            <Icon name="chevron-left" />
          </Button>
          <!-- The written date is for the reader; `data-day` is the one a test can use. -->
          <span class="chosen" data-testid="weight-day" data-day={day}>
            {day ? formatDate(day, 'long') : ''}
          </span>
          <Button
            variant="quiet"
            data-testid="weight-day-forward"
            aria-label={t('nutrition.nextDay')}
            disabled={day >= data.today}
            onclick={() => shiftDay(1)}
          >
            <Icon name="chevron-right" />
          </Button>
        </div>
      </div>

      <div class="form">
        <TextField
          testid="weight-value"
          label={t('weight.weight')}
          type="numeric"
          suffix={unit}
          bind:value={typed}
        />
        <TextField
          testid="weight-fat"
          label={t('weight.bodyFat')}
          type="numeric"
          suffix="%"
          bind:value={fat}
        />
        <div class="action">
          <Button data-testid="weight-save" disabled={!canSave} onclick={save}>
            {t('common.save')}
          </Button>
        </div>
      </div>
      {#if saveFailure}
        <p class="failure" data-testid="weight-save-failure">{t(`error.${saveFailure}`)}</p>
      {:else if saved}
        <p class="saved" data-testid="weight-saved">{t('weight.saved')}</p>
      {/if}
    </Panel>

    <Panel title={t('weight.trend')} testid="weight-trend" busy={reloading}>
      {#snippet actions()}
        <div class="window">
          <SelectField
            testid="weight-window"
            label={t('weight.window')}
            value={String(days)}
            options={windowOptions}
            onchange={(value: string) => (days = Number(value))}
          />
        </div>
      {/snippet}

      <p class="count" data-testid="weight-days">
        {t('weight.daysMeasured', { count: data.trend.days_with_data })}
      </p>

      {#if !data.trend.points.length}
        <EmptyState testid="weight-no-days" title={t('weight.nothingInWindow')} />
      {:else}
        <Chart
          label={t('weight.weight')}
          unit={unit}
          x={chart.x}
          y={chart.y}
          xFormat={chart.xFormat}
          xLabel={t('activity.date')}
          marks="points"
          xIncrs={DAY_STEPS}
          fit={chart.fit}
          fitLabel={t('weight.fittedLine')}
          colour="var(--metric-weight)"
          format={(value: number, decimals: number) => formatNumber(value, Math.max(1, decimals))}
          height={170}
          caption={false}
        />
        {#if data.trend.trend}
          <p class="change" data-testid="weight-change">{changeLabel}</p>
          <!--
            Said on the one screen whose trend has no good direction. Every other trend says
            which way is better, so the absence has to be stated rather than left as a gap the
            reader fills in: the same half-kilogram is a win to one person and a loss to another.
          -->
          <p class="aside" data-testid="weight-no-direction">{t('weight.noDirection')}</p>
        {:else}
          <p class="aside" data-testid="weight-needmore">
            {t('weight.needMore', { count: data.trend.days_needed })}
          </p>
        {/if}
      {/if}
    </Panel>

    <Panel title={t('weight.log')} testid="weight-log">
      {#snippet actions()}
        {#if data?.entries.length}
          <Badge>{t('weight.daysMeasured', { count: data.entries.length })}</Badge>
        {/if}
      {/snippet}

      {#if !data.entries.length}
        <EmptyState
          testid="weight-empty"
          title={t('weight.noWeights')}
          body={t('weight.noWeightsHint')}
        />
      {:else}
        {#if anythingIsEditable}
          <DataTable
            {columns}
            {rows}
            caption={t('weight.log')}
            actionsLabel={t('common.delete')}
          >
            {#snippet actions(row: Row)}
              {#if row.editable}
                <Button
                  variant="quiet"
                  data-testid="weight-remove-{row.isoDay}"
                  onclick={() => askToRemove(row.isoDay ?? '')}
                >
                  {t('weight.remove')}
                </Button>
              {:else}
                <span class="synced" title={t('weight.syncedNotEditable')}>–</span>
              {/if}
            {/snippet}
          </DataTable>
        {:else}
          <!-- No column at all when no row is this application's to remove: forty rows of a dash
               under a heading that says "Delete" reads as a control that is broken rather than
               as one that does not apply. -->
          <DataTable {columns} {rows} caption={t('weight.log')} />
        {/if}
        {#if data.entries.length > MOST_ROWS}
          <p class="aside" data-testid="weight-capped">
            {t('weight.showingNewest', { shown: MOST_ROWS, total: data.entries.length })}
          </p>
        {/if}
        {#if data.entries.some((entry) => entry.others.length)}
          <p class="aside" data-testid="weight-wins">{t('weight.yourFigureWins')}</p>
        {/if}
      {/if}
    </Panel>
  {/if}
</div>

<ConfirmDialog
  bind:open={confirming}
  title={t('weight.removeTitle')}
  confirmLabel={t('weight.remove')}
  testid="weight-remove-dialog"
  onconfirm={confirmRemoval}
>
  <!--
    Guarded, and the guard is load-bearing. A `<dialog>` is in the document before it is opened,
    so this body renders on first paint with `removingDay` still empty -- and `formatDate('')`
    is `Intl` on an invalid date, which throws `RangeError: Invalid time value`. That killed the
    render of the whole screen, which then sat on its loading skeleton for ever. Neither
    `svelte-check` nor a component test saw it: it is a runtime throw in markup that type-checks.
  -->
  {#if removingDay}
    <p>{t('weight.removeBody', { date: formatDate(removingDay) })}</p>
  {/if}
  {#if removalFailure}
    <p class="failure">{t(`error.${removalFailure}`)}</p>
  {/if}
</ConfirmDialog>

<style>
  /* A column stack, as the nutrition and data screens are, not a grid.
     A grid item's automatic minimum size is its min-content, so the log table -- wider than the
     column once a row carries a second line and a removal control -- stretched the column instead
     of scrolling inside its own wrapper. Measured at a 768 px viewport: the log panel's
     min-content was 805 px in English and 926 in Polish, and the page scrolled sideways, the only
     screen in the application that did. A stacked flex item takes the container's width, so
     `DataTable`'s own `overflow-x: auto` does the scrolling it was written to do. */
  .screen {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }

  /* 13rem, the same floor the nutrition diary's field grid uses, because the fields hold the
     same kind of thing: a label, a number and a unit. 9rem was narrower than the controls
     themselves and left the grid overflowing its column. */
  .form {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr));
    gap: var(--space-3);
    align-items: end;
  }

  .action {
    display: flex;
  }

  .pick {
    display: grid;
    gap: var(--space-1);
    margin-bottom: var(--space-3);
  }

  .field-label {
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .move {
    display: flex;
    align-items: center;
    gap: var(--space-1);
  }

  /* A floor wide enough for the longest written date in either language, so the arrows stay put
     instead of sliding as the date under them changes length. The diary's own stepper sets the
     same floor on its heading for the same reason. */
  .chosen {
    min-width: 16ch;
    text-align: center;
    font-size: var(--text-sm);
    white-space: nowrap;
  }

  .window {
    min-width: 9rem;
  }

  .count,
  .aside,
  .change,
  .failure,
  .saved {
    margin: var(--space-2) 0 0;
    font-size: var(--text-sm);
  }

  .count,
  .aside {
    color: var(--text-muted);
  }

  .change {
    color: var(--text);
    font-variant-numeric: tabular-nums;
  }

  .failure {
    color: var(--danger);
  }

  .saved {
    color: var(--success);
  }

  .synced {
    color: var(--text-muted);
  }
</style>
