<script lang="ts">
  /**
   * A target of its own for any weekday, with the whole week in view.
   *
   * The everyday target is set on the Nutrition screen, beside the bars it is drawn against; a
   * weekday given its own here uses that instead (`diary.target_for`). Kept apart from the diary
   * because a weekday rule is about the week, and the diary shows one day at a time.
   *
   * Weekdays are numbered as the backend numbers them, Monday 0 to Sunday 6, and named by `Intl`
   * through `weekdayName`, so the row that says Sunday is the row the server calls 6.
   */
  import { onMount } from 'svelte'
  import {
    ApiError,
    clearNutritionTarget,
    getNutritionTargets,
    setNutritionTarget,
    type NutritionTarget,
  } from '../lib/api'
  import Button from '../lib/components/Button.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import {
    formatEditable,
    formatNumber,
    parseNumber,
    t,
    weekdayName,
  } from '../lib/i18n/index.svelte'

  const EVERYDAY = -1
  const WEEK = [0, 1, 2, 3, 4, 5, 6]

  let targets = $state<NutritionTarget[] | null>(null)
  let loadFailure = $state('')
  let failure = $state('')
  let busy = $state(false)

  /** The weekday being edited, or null. One at a time, below the table. */
  let editing = $state<number | null>(null)
  let kcal = $state('')
  let protein = $state('')
  let carbs = $state('')
  let fat = $state('')
  let water = $state('')

  const everyday = $derived(targets?.find((row) => row.weekday === EVERYDAY) ?? null)
  const own = $derived(
    new Map((targets ?? []).filter((row) => row.weekday >= 0).map((row) => [row.weekday, row])),
  )
  const kcalTyped = $derived(parseNumber(kcal))

  function codeOf(error: unknown): string {
    return error instanceof ApiError ? error.code : 'request_failed'
  }

  async function load() {
    loadFailure = ''
    try {
      targets = await getNutritionTargets()
    } catch (error) {
      loadFailure = codeOf(error)
    }
  }

  onMount(load)

  /** A target's figures in one line: energy, then whichever of the rest were set. */
  function figures(row: NutritionTarget): string {
    const parts = [`${formatNumber(row.kcal)} ${t('units.kcal')}`]
    if (row.protein_g != null)
      parts.push(`${t('nutrition.protein')} ${formatNumber(row.protein_g, 1)} ${t('units.g')}`)
    if (row.carbs_g != null)
      parts.push(`${t('nutrition.carbs')} ${formatNumber(row.carbs_g, 1)} ${t('units.g')}`)
    if (row.fat_g != null)
      parts.push(`${t('nutrition.fat')} ${formatNumber(row.fat_g, 1)} ${t('units.g')}`)
    if (row.water_ml != null)
      parts.push(`${t('nutrition.water')} ${formatNumber(row.water_ml)} ${t('units.ml')}`)
    return parts.join(' · ')
  }

  /**
   * A stored figure as the field shows it: the language's decimal separator and no grouping, so
   * that a form saved untouched stores what it was filled with (see `formatEditable`).
   */
  function field(value: number | null): string {
    return value == null ? '' : formatEditable(value)
  }

  /** Open the form for *weekday*, starting from its own target, else from the everyday one. */
  function edit(weekday: number) {
    const start = own.get(weekday) ?? everyday
    kcal = field(start?.kcal ?? null)
    protein = field(start?.protein_g ?? null)
    carbs = field(start?.carbs_g ?? null)
    fat = field(start?.fat_g ?? null)
    water = field(start?.water_ml ?? null)
    failure = ''
    editing = weekday
  }

  function optional(value: string): number | null {
    const parsed = parseNumber(value)
    return parsed >= 0 ? parsed : null
  }

  async function run(action: () => Promise<unknown>): Promise<boolean> {
    busy = true
    failure = ''
    let done = false
    try {
      await action()
      done = true
    } catch (error) {
      failure = codeOf(error)
    }
    await load()
    busy = false
    return done
  }

  async function save() {
    if (editing === null || !(kcalTyped > 0)) return
    const weekday = editing
    const waterTyped = optional(water)
    const ok = await run(() =>
      setNutritionTarget({
        weekday,
        kcal: kcalTyped,
        protein_g: optional(protein),
        carbs_g: optional(carbs),
        fat_g: optional(fat),
        water_ml: waterTyped === null ? null : Math.round(waterTyped),
      }),
    )
    if (ok) editing = null
  }

  function clear(weekday: number) {
    if (editing === weekday) editing = null
    void run(() => clearNutritionTarget(weekday))
  }
</script>

<Panel
  title={t('settings.targetsTitle')}
  description={t('settings.targetsNote')}
  testid="weekday-targets"
  {busy}
>
  {#if loadFailure}
    <ErrorState title={t('state.errorTitle')} message={t(`error.${loadFailure}`)} />
  {:else if !targets}
    <LoadingState label={t('state.loading')} rows={3} />
  {:else}
    <p class="everyday" data-testid="targets-everyday">
      {#if everyday}
        {t('settings.targetsEveryday')} <span class="num">{figures(everyday)}</span>
      {:else}
        {t('settings.targetsNoEveryday')}
      {/if}
    </p>

    <table class="week">
      <thead>
        <tr>
          <th scope="col">{t('settings.targetsDay')}</th>
          <th scope="col">{t('settings.targetsTarget')}</th>
          <th scope="col"><span class="visually-hidden">{t('settings.targetsActions')}</span></th>
        </tr>
      </thead>
      <tbody>
        {#each WEEK as weekday (weekday)}
          {@const row = own.get(weekday)}
          <tr data-testid="target-day-{weekday}">
            <th scope="row">{weekdayName(weekday)}</th>
            <td>
              {#if row}
                <span class="num">{figures(row)}</span>
              {:else}
                <span class="muted">{t('settings.targetsUsesEveryday')}</span>
              {/if}
            </td>
            <td class="actions">
              <Button
                variant="quiet"
                disabled={busy}
                onclick={() => edit(weekday)}
                aria-label={t(row ? 'settings.targetsChangeFor' : 'settings.targetsSetFor', {
                  day: weekdayName(weekday),
                })}
                data-testid="target-edit-{weekday}"
              >
                {row ? t('settings.targetsChange') : t('settings.targetsSet')}
              </Button>
              {#if row}
                <Button
                  variant="quiet"
                  disabled={busy}
                  onclick={() => clear(weekday)}
                  aria-label={t('settings.targetsClearFor', { day: weekdayName(weekday) })}
                  data-testid="target-clear-{weekday}"
                >
                  {t('settings.targetsClear')}
                </Button>
              {/if}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>

    {#if editing !== null}
      <form
        class="editor"
        data-testid="target-editor"
        onsubmit={(event) => {
          event.preventDefault()
          void save()
        }}
      >
        <h3>{t('settings.targetsFormTitle', { day: weekdayName(editing) })}</h3>
        <div class="fields">
          <TextField bind:value={kcal} label={t('nutrition.energy')} type="numeric" suffix={t('units.kcal')} testid="weekday-target-kcal" />
          <TextField bind:value={protein} label={t('nutrition.protein')} type="numeric" suffix={t('units.g')} testid="weekday-target-protein" />
          <TextField bind:value={carbs} label={t('nutrition.carbs')} type="numeric" suffix={t('units.g')} testid="weekday-target-carbs" />
          <TextField bind:value={fat} label={t('nutrition.fat')} type="numeric" suffix={t('units.g')} testid="weekday-target-fat" />
          <TextField bind:value={water} label={t('nutrition.water')} type="numeric" suffix={t('units.ml')} testid="weekday-target-water" />
        </div>
        <div class="row">
          <Button
            type="submit"
            variant="primary"
            disabled={busy || !(kcalTyped > 0)}
            data-testid="weekday-target-save"
          >
            {t('nutrition.save')}
          </Button>
          <Button variant="quiet" disabled={busy} onclick={() => (editing = null)}>
            {t('nutrition.cancel')}
          </Button>
        </div>
      </form>
    {/if}

    {#if failure}
      <p class="failure" role="alert" data-testid="weekday-targets-failure">
        {t(`error.${failure}`)}
      </p>
    {/if}
  {/if}
</Panel>

<style>
  .everyday {
    margin: 0 0 var(--space-3);
  }

  .num {
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
  }

  .muted {
    color: var(--text-muted);
  }

  .week {
    width: 100%;
    border-collapse: collapse;
  }

  .week th,
  .week td {
    text-align: left;
    padding: var(--space-2) var(--space-2) var(--space-2) 0;
    border-bottom: var(--border-width) solid var(--border);
    vertical-align: middle;
  }

  .week thead th {
    color: var(--text-muted);
    font-size: var(--text-sm);
    font-weight: 600;
  }

  .week tbody th {
    font-weight: 600;
    white-space: nowrap;
  }

  /* As specific as the rule above, which would otherwise keep the buttons at the left. */
  .week td.actions {
    text-align: right;
    white-space: nowrap;
  }

  .editor {
    margin-top: var(--space-4);
  }

  .editor h3 {
    margin: 0 0 var(--space-3);
    font-size: var(--text-md);
  }

  .fields {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(13rem, 1fr));
    gap: var(--space-3);
  }

  .row {
    display: flex;
    gap: var(--space-2);
    margin-top: var(--space-3);
  }

  .failure {
    margin: var(--space-3) 0 0;
    color: var(--danger);
  }
</style>
