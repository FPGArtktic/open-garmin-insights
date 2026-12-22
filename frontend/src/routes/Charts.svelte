<script lang="ts">
  /**
   * The chart builder: choose what to draw from the catalogue, arrange it, and save the choice.
   *
   * A layout holds identifiers only -- a metric, a range, a sport -- so it is never stale: the
   * figures are fetched each time, in the units and the language in force today. Every series
   * comes from the function the matching screen uses, so a chart here and its screen agree.
   *
   * What the catalogue leaves out is deliberate and recorded in ADR 0023: no pace or efficiency
   * across sessions until sessions have a type, and no chart of two sports at once.
   */
  import { onMount } from 'svelte'

  import {
    ApiError,
    createChartLayout,
    deleteChartLayout,
    getChartCatalogue,
    getChartSeries,
    listChartLayouts,
    listSports,
    updateChartLayout,
    type ChartCatalogue,
    type ChartLayout,
    type ChartMetricInfo,
    type ChartSeries,
    type SportCount,
  } from '../lib/api'
  import {
    chartData,
    chartTitle,
    displayUnit,
    estimatedDays,
    metricColour,
    rangeLabel,
  } from '../lib/charts'
  import Button from '../lib/components/Button.svelte'
  import Chart from '../lib/components/Chart.svelte'
  import ConfirmDialog from '../lib/components/ConfirmDialog.svelte'
  import EmptyState from '../lib/components/EmptyState.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import Icon from '../lib/components/Icon.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import { t } from '../lib/i18n/index.svelte'
  import { sportLabel } from '../lib/sport'

  type Working = {
    key: number
    metric: string
    range: number
    sport: string | null
    problem: string | null
  }
  type Loaded = { series: ChartSeries } | { error: string }

  const NEW = 'new'

  let catalogue = $state<ChartCatalogue | null>(null)
  let layouts = $state<ChartLayout[]>([])
  let sports = $state<SportCount[]>([])
  let failure = $state('')

  let selected = $state(NEW)
  let name = $state('')
  let charts = $state<Working[]>([])
  let layoutProblem = $state<string | null>(null)
  let dirty = $state(false)
  let saving = $state(false)
  let saved = $state(false)
  let saveError = $state('')
  let deleting = $state(false)
  let confirmDelete = $state(false)

  let addMetric = $state('')
  let addRange = $state('')
  let addSport = $state('')

  let loaded = $state<Record<string, Loaded>>({})
  /** Plain on purpose: read inside the effect below, a `$state` here would make it re-run itself. */
  const requested: Record<string, boolean> = {}
  let nextKey = 0

  const infoOf = (metric: string): ChartMetricInfo | undefined =>
    catalogue?.metrics.find((info) => info.metric === metric)

  const keyOf = (chart: { metric: string; range: number; sport: string | null }) =>
    `${chart.metric}|${chart.range}|${chart.sport ?? ''}`

  onMount(async () => {
    try {
      const [found, saved_, present] = await Promise.all([
        getChartCatalogue(),
        listChartLayouts(),
        listSports(),
      ])
      catalogue = found
      layouts = saved_.layouts
      sports = present
      const first = found.metrics[0]
      if (first) chooseMetric(first.metric)
      // The layout last saved, so the screen opens where the person left it. One this version
      // cannot draw is never opened on its own; it waits in the list to be chosen or deleted.
      const opening = saved_.layouts
        .filter((layout) => !layout.problem)
        .sort((a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at))[0]
      if (opening) open(String(opening.chart_layout_id))
    } catch (error) {
      failure = error instanceof ApiError ? error.code : 'unexpected_error'
    }
  })

  // Fetch what is on screen and not yet asked for. A key is asked for once per visit: a layout
  // that shows the same chart twice makes one request, and a unit change converts the figures
  // already here rather than fetching them again.
  $effect(() => {
    for (const chart of charts) {
      if (chart.problem) continue
      const key = keyOf(chart)
      if (requested[key]) continue
      requested[key] = true
      getChartSeries(chart)
        .then((series) => (loaded[key] = { series }))
        .catch((error: unknown) => {
          loaded[key] = { error: error instanceof ApiError ? error.code : 'unexpected_error' }
          requested[key] = false
        })
    }
  })

  function open(value: string) {
    selected = value
    saved = false
    saveError = ''
    dirty = false
    const layout = layouts.find((item) => String(item.chart_layout_id) === value)
    name = layout?.name ?? ''
    layoutProblem = layout?.problem ?? null
    charts = (layout?.charts ?? []).map((chart) => ({ ...chart, key: nextKey++ }))
  }

  function chooseMetric(metric: string) {
    addMetric = metric
    const info = infoOf(metric)
    addRange = String(info?.default_range ?? '')
    addSport = ''
  }

  function changed() {
    dirty = true
    saved = false
    saveError = ''
  }

  function add() {
    const info = infoOf(addMetric)
    if (!info || !catalogue || charts.length >= catalogue.max_charts) return
    charts.push({
      key: nextKey++,
      metric: info.metric,
      range: Number(addRange),
      sport: info.by_sport && addSport ? addSport : null,
      problem: null,
    })
    changed()
  }

  function move(index: number, by: number) {
    const target = index + by
    if (target < 0 || target >= charts.length) return
    const [chart] = charts.splice(index, 1)
    if (chart) charts.splice(target, 0, chart)
    changed()
  }

  function remove(index: number) {
    charts.splice(index, 1)
    changed()
  }

  async function save(asNew: boolean) {
    saving = true
    saveError = ''
    const specs = charts.map(({ metric, range, sport }) => ({ metric, range, sport }))
    try {
      const layout =
        asNew || selected === NEW
          ? await createChartLayout(name, specs)
          : await updateChartLayout(Number(selected), name, specs)
      layouts = (await listChartLayouts()).layouts
      open(String(layout.chart_layout_id))
      saved = true
    } catch (error) {
      saveError = error instanceof ApiError ? error.code : 'unexpected_error'
    } finally {
      saving = false
    }
  }

  async function remove_layout() {
    if (selected === NEW) return
    deleting = true
    try {
      await deleteChartLayout(Number(selected))
      layouts = (await listChartLayouts()).layouts
      confirmDelete = false
      open(NEW)
    } catch (error) {
      saveError = error instanceof ApiError ? error.code : 'unexpected_error'
      confirmDelete = false
    } finally {
      deleting = false
    }
  }

  const layoutOptions = $derived([
    { value: NEW, label: t('charts.newLayout') },
    ...layouts.map((layout) => ({ value: String(layout.chart_layout_id), label: layout.name })),
  ])

  const metricOptions = $derived(
    (catalogue?.metrics ?? []).map((info) => ({
      value: info.metric,
      label: `${t(`charts.group.${info.group}`)} · ${t(`charts.metric.${info.metric}`)}`,
    })),
  )

  const addInfo = $derived(infoOf(addMetric))

  const rangeOptions = $derived(
    (addInfo?.ranges ?? []).map((range) => ({
      value: String(range),
      label: rangeLabel(addInfo!, range),
    })),
  )

  const sportOptions = $derived([
    { value: '', label: t('charts.allSports') },
    ...sports.map((item) => ({ value: item.sport, label: sportLabel(item.sport) })),
  ])

  const full = $derived(catalogue ? charts.length >= catalogue.max_charts : false)
  const unsaveable = $derived(charts.some((chart) => chart.problem))
  // A layout this version cannot read is never written over: saving would replace a row the
  // person may still open in the version that wrote it. It can be deleted, deliberately.
  const canSave = $derived(!saving && name.trim().length > 0 && !unsaveable && !layoutProblem)
</script>

<div class="screen">
  {#if failure}
    <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
  {:else if !catalogue}
    <LoadingState label={t('state.loading')} rows={4} />
  {:else}
    <Panel title={t('charts.title')} description={t('charts.description')} testid="charts-builder">
      <div class="row">
        <SelectField
          label={t('charts.layout')}
          options={layoutOptions}
          value={selected}
          onchange={open}
          testid="charts-layout"
        />
        <TextField label={t('charts.name')} bind:value={name} testid="charts-name" />
      </div>
      <div class="actions">
        <Button
          variant="primary"
          disabled={!canSave}
          onclick={() => save(false)}
          data-testid="charts-save"
        >
          {t('common.save')}
        </Button>
        {#if selected !== NEW}
          <Button disabled={!canSave} onclick={() => save(true)} data-testid="charts-save-new">
            {t('charts.saveAsNew')}
          </Button>
          <Button
            variant="quiet"
            onclick={() => (confirmDelete = true)}
            data-testid="charts-delete"
          >
            {t('charts.delete')}
          </Button>
        {/if}
        {#if saved && !dirty}
          <span class="note" role="status" data-testid="charts-saved">{t('charts.saved')}</span>
        {:else if dirty}
          <span class="note" data-testid="charts-unsaved">{t('charts.unsaved')}</span>
        {/if}
      </div>
      {#if saveError}
        <p class="error" role="alert" data-testid="charts-save-error">
          {t(`error.${saveError}`)}
        </p>
      {/if}
      {#if unsaveable}
        <p class="note" data-testid="charts-unsaveable">{t('charts.removeBeforeSaving')}</p>
      {/if}

      <fieldset class="add" disabled={full}>
        <legend>{t('charts.add')}</legend>
        <div class="row">
          <SelectField
            label={t('charts.metricLabel')}
            options={metricOptions}
            value={addMetric}
            onchange={chooseMetric}
            testid="charts-add-metric"
          />
          <SelectField
            label={t('charts.range')}
            options={rangeOptions}
            bind:value={addRange}
            testid="charts-add-range"
          />
          {#if addInfo?.by_sport}
            <SelectField
              label={t('charts.sport')}
              options={sportOptions}
              bind:value={addSport}
              testid="charts-add-sport"
            />
          {/if}
        </div>
        <div class="actions">
          <Button onclick={add} disabled={full} data-testid="charts-add">
            <Icon name="plus" />
            {t('charts.addButton')}
          </Button>
          {#if full}
            <span class="note">{t('charts.full', { count: catalogue.max_charts })}</span>
          {/if}
        </div>
      </fieldset>
    </Panel>

    {#if layoutProblem}
      <Panel testid="charts-layout-problem">
        <p class="note">{t(`charts.problem.${layoutProblem}`)}</p>
      </Panel>
    {:else if !charts.length}
      <Panel>
        <EmptyState
          title={t('charts.emptyTitle')}
          body={t('charts.emptyBody')}
          testid="charts-empty"
        />
      </Panel>
    {:else}
      <div class="grid" data-testid="charts-grid">
        {#each charts as chart, index (chart.key)}
          {@const info = infoOf(chart.metric)}
          {@const title = info ? chartTitle(chart.metric, chart.sport) : chart.metric}
          {@const entry = loaded[keyOf(chart)]}
          <section class="card" data-testid="chart-card" data-metric={chart.metric}>
            <header>
              <div class="heading">
                <h3>{title}</h3>
                {#if info && !chart.problem}
                  <span class="range" data-testid="chart-unit">
                    {[displayUnit(chart.metric), rangeLabel(info, chart.range)]
                      .filter(Boolean)
                      .join(' · ')}
                  </span>
                {/if}
              </div>
              <div class="tools">
                <Button
                  variant="quiet"
                  disabled={index === 0}
                  onclick={() => move(index, -1)}
                  aria-label={t('charts.moveEarlier', { title })}
                  data-testid="chart-earlier"
                >
                  <Icon name="chevron-left" />
                </Button>
                <Button
                  variant="quiet"
                  disabled={index === charts.length - 1}
                  onclick={() => move(index, 1)}
                  aria-label={t('charts.moveLater', { title })}
                  data-testid="chart-later"
                >
                  <Icon name="chevron-right" />
                </Button>
                <Button
                  variant="quiet"
                  onclick={() => remove(index)}
                  aria-label={t('charts.remove', { title })}
                  data-testid="chart-remove"
                >
                  <Icon name="trash" />
                </Button>
              </div>
            </header>

            {#if chart.problem}
              <p class="note" data-testid="chart-problem">{t(`charts.problem.${chart.problem}`)}</p>
            {:else if !entry}
              <LoadingState label={t('state.loading')} rows={2} />
            {:else if 'error' in entry}
              <p class="error" role="alert">{t(`error.${entry.error}`)}</p>
            {:else}
              {@const series = entry.series}
              {@const data = chartData(series)}
              {@const measured = series.points.some((point) => point.value != null && point.value !== 0)}
              {#if !measured}
                <p class="note" data-testid="chart-nothing">{t('charts.nothing')}</p>
              {:else}
                <Chart
                  label={title}
                  unit={displayUnit(series.metric)}
                  x={data.x}
                  y={data.y}
                  fit={data.fit}
                  fitLabel={t('recovery.fittedLine')}
                  xFormat={data.xFormat}
                  xLabel={t(series.period === 'week' ? 'charts.weekOf' : 'activity.date')}
                  xIncrs={data.xIncrs}
                  xPad={data.xPad}
                  marks={series.marks}
                  colour={metricColour(series.metric, series.sport)}
                  height={170}
                  caption={false}
                />
              {/if}
              <ul class="notes">
                {#if info?.fit && series.fit == null && series.days_needed != null}
                  <li data-testid="chart-needmore">
                    {t('charts.needMore', {
                      count: series.days_needed,
                      have: series.days_with_data ?? 0,
                    })}
                  </li>
                {/if}
                {#if series.marks === 'bars' && series.points.at(-1)?.complete === false}
                  <li>
                    {t(series.period === 'week' ? 'charts.weekRunning' : 'charts.dayRunning')}
                  </li>
                {/if}
                {#if estimatedDays(series) > 0}
                  <li data-testid="chart-estimated">
                    {t('charts.estimated', { count: estimatedDays(series) })}
                  </li>
                {/if}
              </ul>
            {/if}
          </section>
        {/each}
      </div>
    {/if}
  {/if}
</div>

<ConfirmDialog
  bind:open={confirmDelete}
  title={t('charts.deleteTitle', { name })}
  confirmLabel={t('charts.delete')}
  busy={deleting}
  onconfirm={remove_layout}
  testid="charts-delete-dialog"
>
  <p>{t('charts.deleteBody')}</p>
</ConfirmDialog>

<style>
  .screen {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }

  .row {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-3);
  }

  .row > :global(*) {
    flex: 1 1 14rem;
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
    margin-top: var(--space-3);
  }

  .add {
    margin: var(--space-4) 0 0;
    padding: var(--space-3) 0 0;
    border: 0;
    border-top: var(--border-width) solid var(--border);
  }

  .add legend {
    padding: 0;
    font-size: var(--text-sm);
    font-weight: var(--weight-strong);
    color: var(--text);
  }

  .note {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .error {
    margin: var(--space-2) 0 0;
    font-size: var(--text-sm);
    color: var(--danger);
  }

  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 30rem), 1fr));
    gap: var(--space-4);
  }

  .card {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    padding: var(--space-3) var(--space-4);
    background: var(--bg-raised);
    border: var(--border-width) solid var(--border);
    border-radius: var(--radius);
    box-shadow: var(--shadow-raised);
    min-width: 0;
  }

  header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: var(--space-2);
  }

  .heading {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--space-2);
    min-width: 0;
  }

  h3 {
    margin: 0;
    font-size: var(--text-sm);
    font-weight: var(--weight-strong);
    color: var(--text);
  }

  .range {
    font-family: var(--font-mono);
    font-size: var(--text-xs);
    color: var(--text-muted);
  }

  .tools {
    display: flex;
    gap: var(--space-1);
    flex-shrink: 0;
  }

  .notes {
    margin: 0;
    padding: 0;
    list-style: none;
    font-size: var(--text-xs);
    color: var(--text-muted);
  }
</style>
