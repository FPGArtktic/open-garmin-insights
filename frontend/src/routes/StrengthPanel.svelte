<script lang="ts">
  /**
   * A gym session's sets: what the watch recorded, what the athlete added, and what cannot be
   * right.
   *
   * Three things are kept apart, because the file cannot tell them apart by itself:
   * - reps, times and rests are the watch's, and are shown as the watch's;
   * - a load exists only where the watch recorded one or the athlete typed one, and a session
   *   with no load anywhere gets **no volume**, not a volume of zero kilograms;
   * - the watch's `category` array does not identify the exercise, so it is worded as a guess
   *   beside the athlete's own name for it, never in its place.
   *
   * The backend decides which set is impossible and why; this panel only says it. A flagged set
   * still counts until the athlete leaves it out. A change is saved through one request carrying
   * the name, the load and the exclusion together, because the server replaces all three.
   */
  import { tick } from 'svelte'

  import { editSet, type StrengthSet, type StrengthSets } from '../lib/api'
  import Button from '../lib/components/Button.svelte'
  import DataTable, { type Column, type Row } from '../lib/components/DataTable.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import StatRow, { type Stat } from '../lib/components/StatRow.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import Toggle from '../lib/components/Toggle.svelte'
  import {
    formatDuration,
    formatEditable,
    formatNumber,
    parseNumber,
    t,
  } from '../lib/i18n/index.svelte'
  import { flagReason, watchWords } from '../lib/recording'
  import {
    formatWeight,
    fromDisplayWeight,
    toDisplayWeight,
    weightUnit,
  } from '../lib/units.svelte'

  /** The server's own limits, checked here too so a slip is caught before it is sent. */
  const MAX_LABEL_CHARS = 80
  const MAX_LOAD_KG = 1000

  let { strength: given }: { strength: StrengthSets } = $props()

  // What the panel shows: the sets the screen loaded, then whatever a save returned.
  let saved = $state<StrengthSets | null>(null)
  const strength = $derived(saved && saved.activity_id === given.activity_id ? saved : given)
  const summary = $derived(strength.summary)

  /** The number a person counts sets by. A rest is not a set, so it takes no number. */
  const numbers = $derived.by(() => {
    const found: Record<number, number> = {}
    let count = 0
    for (const item of strength.sets) {
      if (item.set_type === 'active') found[item.set_index] = ++count
    }
    return found
  })

  function weight(kilograms: number): string {
    const measure = formatWeight(kilograms)
    return `${measure.value} ${measure.unit}`
  }

  const stats = $derived.by((): Stat[] => {
    const shown: Stat[] = [
      { label: t('strength.sets'), value: formatNumber(summary.active_sets) },
      { label: t('strength.reps'), value: formatNumber(summary.repetitions) },
      { label: t('strength.timeUnderLoad'), value: formatDuration(summary.time_under_load_s) },
      { label: t('strength.rest'), value: formatDuration(summary.rest_s) },
      {
        label: t('strength.workToRest'),
        value:
          summary.work_to_rest_ratio == null ? '–' : formatNumber(summary.work_to_rest_ratio, 2),
      },
    ]
    // Only with a load behind it. Without one there is no figure at all, not a zero.
    if (summary.volume_kg != null) {
      shown.push({
        label: t('strength.volume'),
        value: formatNumber(toDisplayWeight(summary.volume_kg)),
        unit: weightUnit(),
        tone: 'accent',
      })
    }
    return shown
  })

  /** The session's own total disagrees with its sets: compared only while nothing is left out. */
  const totalDiffers = $derived(
    summary.total_reps_reported != null &&
      summary.excluded_sets === 0 &&
      summary.total_reps_reported !== summary.repetitions,
  )

  const columns = $derived<Column[]>([
    { key: 'set', label: t('strength.columnSet') },
    { key: 'time', label: t('strength.columnTime'), numeric: true },
    { key: 'reps', label: t('strength.columnReps'), numeric: true },
    { key: 'load', label: t('strength.columnLoad'), numeric: true, sub: 'loadSource' },
    { key: 'exercise', label: t('strength.columnExercise'), sub: 'suggestion', wrap: true },
    { key: 'check', label: t('strength.columnCheck'), wrap: true },
  ])

  function reasons(item: StrengthSet): string[] {
    const found = item.flags.map(flagReason)
    return item.excluded ? [t('strength.leftOut'), ...found] : found
  }

  const rows = $derived<Row[]>(
    strength.sets.map((item) => {
      const active = item.set_type === 'active'
      return {
        index: String(item.set_index),
        set: active ? formatNumber(numbers[item.set_index] ?? 0) : t('strength.restRow'),
        time: item.duration_s == null ? '–' : formatDuration(item.duration_s),
        reps: active && item.repetitions != null ? formatNumber(item.repetitions) : '',
        load: item.effective_load_kg == null ? '' : weight(item.effective_load_kg),
        loadSource:
          item.load_source === 'athlete'
            ? t('strength.loadEntered')
            : item.load_source === 'watch'
              ? t('strength.loadFromWatch')
              : '',
        exercise: item.exercise_label ?? '',
        suggestion:
          active && item.watch_suggestion.length > 0
            ? t('strength.watchSuggested', { words: watchWords(item.watch_suggestion) })
            : '',
        check: reasons(item).join('; '),
      }
    }),
  )

  // -- changing one set ------------------------------------------------------------------------

  let editing = $state<number | null>(null)
  let labelText = $state('')
  let loadText = $state('')
  // The text the load field opened with. Saved untouched, the stored kilograms are sent back as
  // they were: 40 kg shown as 88.18 lb and converted back would drift by a fraction each time.
  let loadStart = ''
  let leaveOut = $state(false)
  let saving = $state(false)
  let failure = $state<string | null>(null)
  let loadError = $state('')
  let announcement = $state('')
  let form = $state<HTMLFormElement | null>(null)

  const chosen = $derived(
    editing == null ? null : (strength.sets.find((item) => item.set_index === editing) ?? null),
  )

  async function open(index: number) {
    const item = strength.sets.find((candidate) => candidate.set_index === index)
    if (!item) return
    editing = index
    labelText = item.exercise_label ?? ''
    loadStart = item.load_kg == null ? '' : formatEditable(toDisplayWeight(item.load_kg), 2)
    loadText = loadStart
    leaveOut = item.excluded
    failure = null
    loadError = ''
    announcement = ''
    await tick()
    form?.scrollIntoView({ block: 'nearest' })
    form?.querySelector<HTMLElement>('input')?.focus()
  }

  function close() {
    editing = null
  }

  /** The load to send, in kilograms, or `undefined` when what was typed cannot be one. */
  function loadToSend(item: StrengthSet): number | null | undefined {
    if (loadText.trim() === loadStart.trim()) return item.load_kg
    if (!loadText.trim()) return null
    const typed = parseNumber(loadText)
    const kilograms = fromDisplayWeight(typed)
    if (!Number.isFinite(kilograms) || kilograms <= 0 || kilograms > MAX_LOAD_KG) return undefined
    return kilograms
  }

  async function save(event: SubmitEvent) {
    event.preventDefault()
    const item = chosen
    if (!item) return
    failure = null
    loadError = ''
    const label = labelText.trim().replace(/\s+/g, ' ')
    if (label.length > MAX_LABEL_CHARS) {
      failure = 'label_too_long'
      return
    }
    const load = loadToSend(item)
    if (load === undefined) {
      loadError = t('strength.loadInvalid', { max: weight(MAX_LOAD_KG) })
      return
    }
    saving = true
    try {
      saved = await editSet(strength.activity_id, item.set_index, {
        exercise_label: label || null,
        load_kg: load,
        excluded: leaveOut,
      })
      editing = null
      announcement = t('strength.saved')
    } catch (error) {
      failure = error instanceof Error ? error.message : 'request_failed'
    } finally {
      saving = false
    }
  }
</script>

{#snippet change(row: Row)}
  {@const number = numbers[Number(row.index)]}
  <Button
    variant="quiet"
    onclick={() => open(Number(row.index))}
    aria-label={number ? t('strength.editSet', { number }) : t('strength.editRest')}
    data-testid="strength-change"
  >
    {t('common.edit')}
  </Button>
{/snippet}

<Panel title={t('strength.title')} testid="strength-panel">
  <div class="body">
    <StatRow {stats} />
    <div class="notes">
      <p class="basis">{t('strength.basis')}</p>
      {#if summary.volume_kg == null && summary.active_sets > 0}
        <p data-testid="strength-no-volume">{t('strength.noVolume')}</p>
      {:else if summary.unloaded_sets > 0}
        <p>{t('strength.partialVolume', { count: summary.unloaded_sets })}</p>
      {/if}
      {#if totalDiffers}
        <p>
          {t('strength.totalDiffers', {
            reported: formatNumber(summary.total_reps_reported ?? 0),
            counted: formatNumber(summary.repetitions),
          })}
        </p>
      {/if}
      {#if summary.flagged_sets > 0}
        <p class="warning" data-testid="strength-flagged">
          {t('strength.flagged', { count: summary.flagged_sets })}
        </p>
      {/if}
      {#if summary.excluded_sets > 0}
        <p>{t('strength.excluded', { count: summary.excluded_sets })}</p>
      {/if}
    </div>
    <div data-testid="strength-table">
      <DataTable
        {columns}
        {rows}
        caption={t('strength.caption')}
        actions={change}
        actionsLabel={t('strength.actions')}
      />
    </div>
    {#if chosen}
      {@const number = numbers[chosen.set_index]}
      <form
        class="edit"
        bind:this={form}
        onsubmit={save}
        aria-labelledby="strength-edit-title"
        data-testid="strength-edit"
      >
        <h3 id="strength-edit-title">
          {number ? t('strength.formTitleSet', { number }) : t('strength.formTitleRest')}
        </h3>
        {#if chosen.set_type === 'active'}
          <div class="fields">
            <TextField
              label={t('strength.exercise')}
              bind:value={labelText}
              hint={chosen.watch_suggestion.length > 0
                ? t('strength.exerciseHint', { words: watchWords(chosen.watch_suggestion) })
                : t('strength.exerciseHintNone')}
              autocomplete="off"
              testid="strength-exercise"
            />
            <TextField
              label={t('strength.load')}
              type="numeric"
              bind:value={loadText}
              suffix={weightUnit()}
              hint={chosen.weight_kg != null
                ? t('strength.loadHintWatch', { load: weight(chosen.weight_kg) })
                : t('strength.loadHint')}
              error={loadError}
              testid="strength-load"
            />
          </div>
        {/if}
        <Toggle
          label={t('strength.leaveOut')}
          description={chosen.flags.length > 0
            ? chosen.flags.map(flagReason).join('; ')
            : t('strength.leaveOutHint')}
          bind:checked={leaveOut}
        />
        <div class="buttons">
          <Button variant="primary" type="submit" disabled={saving} data-testid="strength-save">
            {t('common.save')}
          </Button>
          <Button variant="quiet" onclick={close}>{t('common.cancel')}</Button>
        </div>
        {#if failure}<p class="failure" role="alert">{t(`error.${failure}`)}</p>{/if}
      </form>
    {/if}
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

  .edit {
    display: grid;
    gap: var(--space-3);
    padding-top: var(--space-4);
    border-top: var(--border-width) solid var(--border);
  }

  .edit h3 {
    margin: 0;
    font-size: var(--text-md);
  }

  .fields {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
    gap: var(--space-3);
  }

  .buttons {
    display: flex;
    gap: var(--space-2);
  }

  .failure {
    margin: 0;
    color: var(--danger);
    font-size: var(--text-sm);
  }
</style>
