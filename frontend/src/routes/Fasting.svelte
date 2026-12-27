<script lang="ts">
  /**
   * The fasting counter: start a fast, watch it run, end it, and keep a plain list of past ones.
   *
   * The server stores a span and never counts. This screen counts, from `started_at` and the
   * browser's own clock, once a second and only while a fast runs and the tab is visible: a
   * hidden tab costs nothing, and the next visible second is computed from the instants, so it is
   * exactly right however long the tab slept.
   *
   * Hours and the goal are facts, and that is all the ring shows (ADR 0032). The application
   * never picks a goal: on a first fast nothing is selected, and after that the person's own last
   * goal is offered again. No streak, no badge, no notification.
   */
  import {
    ApiError,
    changeFast,
    deleteFast,
    endFast,
    getFasts,
    startFast,
    type Fast,
    type FastLog,
  } from '../lib/api'
  import Button from '../lib/components/Button.svelte'
  import ConfirmDialog from '../lib/components/ConfirmDialog.svelte'
  import DataTable, { type Column, type Row } from '../lib/components/DataTable.svelte'
  import EmptyState from '../lib/components/EmptyState.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import StatRow from '../lib/components/StatRow.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import {
    elapsedSeconds,
    formatHours,
    formatSpan,
    fromLocalInput,
    OFFERED_GOALS,
    ringFraction,
    secondsToGoal,
    toLocalInput,
  } from '../lib/fasting'
  import {
    formatDateTime,
    formatDuration,
    getLanguage,
    parseNumber,
    t,
  } from '../lib/i18n/index.svelte'
  import FastingRing from './FastingRing.svelte'

  const PAGE = 20

  let log = $state<FastLog | null>(null)
  let older = $state<Fast[]>([])
  let failure = $state<string | null>(null)
  let now = $state(Date.now())
  let announcement = $state('')
  let actionFailure = $state<string | null>(null)
  let busy = $state(false)

  const running = $derived(log?.running ?? null)
  const language = $derived(getLanguage())

  async function load() {
    try {
      const answer = await getFasts(PAGE, 0)
      log = answer
      older = []
      failure = null
      if (choice === null && answer.has_fasted) {
        // The person's own last choice, offered again. Never a goal the application chose.
        choice = answer.last_goal_hours == null ? 'none' : preset(answer.last_goal_hours)
        if (choice === 'other') otherHours = String(answer.last_goal_hours)
      }
    } catch (error) {
      failure = error instanceof ApiError ? error.code : 'error'
    }
  }

  $effect(() => {
    void load()
  })

  /* -- the clock ------------------------------------------------------ */

  /**
   * Ticks once a second while a fast runs and the tab is visible, and not otherwise.
   *
   * Only `running` is read here, so the effect re-runs when a fast starts or ends and never
   * because of its own writes to `now`.
   */
  $effect(() => {
    if (!running) return
    let timer: ReturnType<typeof setInterval> | undefined
    const tick = () => {
      now = Date.now()
    }
    const start = () => {
      if (timer !== undefined) return
      tick()
      timer = setInterval(tick, 1000)
    }
    const stop = () => {
      if (timer !== undefined) clearInterval(timer)
      timer = undefined
    }
    const onVisibility = () => (document.visibilityState === 'visible' ? start() : stop())
    onVisibility()
    document.addEventListener('visibilitychange', onVisibility)
    return () => {
      stop()
      document.removeEventListener('visibilitychange', onVisibility)
    }
  })

  const elapsed = $derived(running ? elapsedSeconds(running.started_at, now) : 0)
  const toGoal = $derived(running ? secondsToGoal(elapsed, running.goal_hours) : null)
  const fraction = $derived(running ? ringFraction(elapsed, running.goal_hours) : 0)

  /**
   * The fast last seen below its goal. A plain variable on purpose: it only remembers, and a
   * fast loaded already past its goal must not be announced as reaching it now.
   */
  let belowGoalFor: number | null = null

  $effect(() => {
    if (!running || toGoal === null) return
    if (toGoal > 0) {
      belowGoalFor = running.fast_id
    } else if (belowGoalFor === running.fast_id) {
      belowGoalFor = null
      announcement = t('fasting.announceGoal', {
        goal: formatHours(running.goal_hours ?? 0, language),
      })
    }
  })

  const ringLabel = $derived.by(() => {
    if (!running) return ''
    const time = formatDuration(elapsed)
    return running.goal_hours == null
      ? t('fasting.ringNoGoal', { time })
      : t('fasting.ringWithGoal', { time, goal: formatHours(running.goal_hours, language) })
  })

  const ringCaption = $derived(
    running?.goal_hours == null
      ? t('fasting.noGoal')
      : t('fasting.ofGoal', { goal: formatHours(running.goal_hours, language) }),
  )

  const runningStats = $derived.by(() => {
    if (!running) return []
    const stats = [{ label: t('fasting.elapsed'), value: formatDuration(elapsed) }]
    if (toGoal !== null) {
      stats.push(
        toGoal > 0
          ? { label: t('fasting.remaining'), value: formatDuration(toGoal) }
          : { label: t('fasting.beyondGoal'), value: formatDuration(-toGoal) },
      )
    }
    return stats
  })

  /* -- starting ------------------------------------------------------- */

  type Choice = number | 'none' | 'other'

  /** `null` until the person chooses: a first fast cannot start on a goal they did not pick. */
  let choice = $state<Choice | null>(null)
  let otherHours = $state('')
  let startEarlier = $state(false)
  let startAt = $state('')

  function preset(hours: number): Choice {
    return (OFFERED_GOALS as readonly number[]).includes(hours) ? hours : 'other'
  }

  const typedOther = $derived(parseNumber(otherHours))
  const otherValid = $derived(Number.isFinite(typedOther) && typedOther >= 1 && typedOther <= 168)

  const chosenGoal = $derived<number | null | undefined>(
    choice === null
      ? undefined
      : choice === 'none'
        ? null
        : choice === 'other'
          ? otherValid
            ? typedOther
            : undefined
          : choice,
  )

  const startInstant = $derived(startEarlier ? fromLocalInput(startAt) : null)
  const canStart = $derived(
    !busy && chosenGoal !== undefined && (!startEarlier || startInstant !== null),
  )

  function chooseEarlier() {
    startEarlier = true
    // The field opens on the present minute, so the person moves it back rather than typing a
    // whole date from nothing.
    if (!startAt) startAt = toLocalInput(Date.now())
  }

  async function start() {
    if (!canStart || chosenGoal === undefined) return
    busy = true
    actionFailure = null
    try {
      await startFast({
        goal_hours: chosenGoal,
        ...(startInstant ? { started_at: startInstant } : {}),
      })
      announcement = t('fasting.announceStarted')
      startEarlier = false
      startAt = ''
      now = Date.now()
      await load()
    } catch (error) {
      actionFailure = error instanceof ApiError ? error.code : 'error'
    } finally {
      busy = false
    }
  }

  async function end() {
    if (!running) return
    busy = true
    actionFailure = null
    try {
      const ended = await endFast(running.fast_id)
      announcement = t('fasting.announceEnded', {
        span: formatSpan(ended.duration_s ?? 0, language),
      })
      await load()
    } catch (error) {
      actionFailure = error instanceof ApiError ? error.code : 'error'
    } finally {
      busy = false
    }
  }

  /* -- correcting ----------------------------------------------------- */

  let editing = $state<Fast | null>(null)
  let editOpen = $state(false)
  let editStart = $state('')
  let editEnd = $state('')
  let editGoal = $state('')
  let editNote = $state('')
  let editFailure = $state<string | null>(null)

  function openEdit(fast: Fast) {
    editing = fast
    editStart = toLocalInput(fast.started_at)
    editEnd = fast.ended_at ? toLocalInput(fast.ended_at) : ''
    editGoal = fast.goal_hours == null ? '' : String(fast.goal_hours)
    editNote = fast.note ?? ''
    editFailure = null
    editOpen = true
  }

  const editGoalValue = $derived(editGoal.trim() === '' ? null : parseNumber(editGoal))
  const editReady = $derived(
    fromLocalInput(editStart) !== null &&
      (!editing?.ended_at || fromLocalInput(editEnd) !== null) &&
      (editGoalValue === null ||
        (Number.isFinite(editGoalValue) && editGoalValue >= 1 && editGoalValue <= 168)),
  )

  async function saveEdit() {
    if (!editing || !editReady) return
    busy = true
    editFailure = null
    const body: Parameters<typeof changeFast>[1] = { goal_hours: editGoalValue }
    // Only a field the person changed is sent, compared at the minute the field shows, so an
    // untouched start keeps its seconds rather than being rounded to the field's minute.
    if (editStart !== toLocalInput(editing.started_at)) {
      body.started_at = fromLocalInput(editStart) ?? undefined
    }
    if (editing.ended_at && editEnd !== toLocalInput(editing.ended_at)) {
      body.ended_at = fromLocalInput(editEnd) ?? undefined
    }
    body.note = editNote.trim() === '' ? null : editNote
    try {
      await changeFast(editing.fast_id, body)
      editOpen = false
      await load()
    } catch (error) {
      editFailure = error instanceof ApiError ? error.code : 'error'
    } finally {
      busy = false
    }
  }

  /* -- deleting ------------------------------------------------------- */

  let removing = $state<Fast | null>(null)
  let removeOpen = $state(false)
  let removeFailure = $state<string | null>(null)

  function askToRemove(fast: Fast) {
    removing = fast
    removeFailure = null
    removeOpen = true
  }

  async function confirmRemove() {
    if (!removing) return
    busy = true
    try {
      await deleteFast(removing.fast_id)
      removeOpen = false
      await load()
    } catch (error) {
      removeFailure = error instanceof ApiError ? error.code : 'error'
    } finally {
      busy = false
    }
  }

  /* -- the list ------------------------------------------------------- */

  const ended = $derived([...(log?.ended ?? []), ...older])
  const byId = $derived(new Map(ended.map((fast) => [String(fast.fast_id), fast])))

  async function showOlder() {
    if (!log) return
    try {
      const answer = await getFasts(PAGE, ended.length)
      older = [...older, ...answer.ended]
    } catch (error) {
      actionFailure = error instanceof ApiError ? error.code : 'error'
    }
  }

  const columns = $derived<Column[]>([
    { key: 'started', label: t('fasting.startedAt') },
    { key: 'ended', label: t('fasting.endedAt') },
    { key: 'span', label: t('fasting.duration'), numeric: true },
    { key: 'goal', label: t('fasting.goal'), numeric: true, sub: 'note' },
  ])

  const rows = $derived<Row[]>(
    ended.map((fast) => ({
      id: String(fast.fast_id),
      started: formatDateTime(fast.started_at),
      ended: fast.ended_at ? formatDateTime(fast.ended_at) : '–',
      span: formatSpan(fast.duration_s ?? 0, language),
      goal: fast.goal_hours == null ? t('fasting.noGoal') : formatHours(fast.goal_hours, language),
      note: fast.note ?? '',
    })),
  )
</script>

<div class="screen">
  {#if failure}
    <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
  {:else if !log}
    <LoadingState label={t('state.loading')} rows={4} />
  {:else}
    {#if running}
      <Panel title={t('fasting.current')} testid="fasting-current">
        <div class="running">
          <FastingRing elapsedS={elapsed} {fraction} label={ringLabel} caption={ringCaption} />
          <div class="side">
            <div data-testid="fasting-stats"><StatRow stats={runningStats} /></div>
            <!-- Words and a date rather than figures, so not in the stat row: its large mono
                 type wrapped a written date over three lines at 1366 px. -->
            <dl class="facts">
              <div>
                <dt>{t('fasting.goal')}</dt>
                <dd data-testid="fasting-goal-text">
                  {running.goal_hours == null
                    ? t('fasting.noGoal')
                    : formatHours(running.goal_hours, language)}
                </dd>
              </div>
              <div>
                <dt>{t('fasting.startedAt')}</dt>
                <dd data-testid="fasting-started-text">{formatDateTime(running.started_at)}</dd>
              </div>
            </dl>
            {#if running.note}
              <p class="note" data-testid="fasting-note">{running.note}</p>
            {/if}
            <div class="actions">
              <Button variant="primary" data-testid="fasting-end" disabled={busy} onclick={end}>
                {t('fasting.end')}
              </Button>
              <Button data-testid="fasting-edit-running" onclick={() => openEdit(running)}>
                {t('fasting.edit')}
              </Button>
              <Button
                variant="quiet"
                data-testid="fasting-remove-running"
                onclick={() => askToRemove(running)}
              >
                {t('fasting.remove')}
              </Button>
            </div>
          </div>
        </div>
      </Panel>
    {:else}
      <Panel title={t('fasting.startTitle')} testid="fasting-start">
        <div class="goal" role="group" aria-labelledby="fasting-goal-label">
          <span class="field-label" id="fasting-goal-label">{t('fasting.goal')}</span>
          <div class="choices">
            {#each OFFERED_GOALS as hours (hours)}
              <Button
                variant={choice === hours ? 'primary' : 'secondary'}
                aria-pressed={choice === hours}
                data-testid="fasting-goal-{hours}"
                onclick={() => (choice = hours)}
              >
                {formatHours(hours, language)}
              </Button>
            {/each}
            <Button
              variant={choice === 'none' ? 'primary' : 'secondary'}
              aria-pressed={choice === 'none'}
              data-testid="fasting-goal-none"
              onclick={() => (choice = 'none')}
            >
              {t('fasting.noGoal')}
            </Button>
            <Button
              variant={choice === 'other' ? 'primary' : 'secondary'}
              aria-pressed={choice === 'other'}
              data-testid="fasting-goal-other"
              onclick={() => (choice = 'other')}
            >
              {t('fasting.otherGoal')}
            </Button>
          </div>
        </div>
        {#if choice === 'other'}
          <div class="other">
            <TextField
              testid="fasting-goal-hours"
              label={t('fasting.goalHours')}
              type="numeric"
              suffix="h"
              hint={t('fasting.goalBounds')}
              bind:value={otherHours}
            />
          </div>
        {/if}

        {#if startEarlier}
          <div class="other">
            <TextField
              testid="fasting-start-at"
              label={t('fasting.startedAt')}
              type="datetime-local"
              hint={t('fasting.startedAtHint')}
              bind:value={startAt}
            />
          </div>
        {/if}

        <div class="actions">
          <Button variant="primary" data-testid="fasting-start-button" disabled={!canStart}
            onclick={start}>
            {startEarlier ? t('fasting.startAt') : t('fasting.startNow')}
          </Button>
          {#if startEarlier}
            <Button variant="quiet" data-testid="fasting-start-now-instead"
              onclick={() => (startEarlier = false)}>
              {t('fasting.startNowInstead')}
            </Button>
          {:else}
            <Button variant="quiet" data-testid="fasting-start-earlier" onclick={chooseEarlier}>
              {t('fasting.startEarlier')}
            </Button>
          {/if}
        </div>
        {#if choice === null}
          <p class="aside" data-testid="fasting-choose-goal">{t('fasting.chooseGoal')}</p>
        {/if}
      </Panel>
    {/if}

    {#if actionFailure}
      <p class="failure" role="alert" data-testid="fasting-failure">{t(`error.${actionFailure}`)}</p>
    {/if}

    <Panel title={t('fasting.history')} testid="fasting-history">
      {#if !ended.length}
        <EmptyState
          testid="fasting-history-empty"
          title={t('fasting.noFasts')}
          body={t('fasting.noFastsHint')}
        />
      {:else}
        <DataTable {columns} {rows} caption={t('fasting.history')} actionsLabel={t('fasting.actions')}>
          {#snippet actions(row: Row)}
            {@const fast = byId.get(row.id ?? '')}
            {#if fast}
              <div class="row-actions">
                <Button variant="quiet" data-testid="fasting-edit-{fast.fast_id}"
                  onclick={() => openEdit(fast)}>
                  {t('fasting.edit')}
                </Button>
                <Button variant="quiet" data-testid="fasting-remove-{fast.fast_id}"
                  onclick={() => askToRemove(fast)}>
                  {t('fasting.remove')}
                </Button>
              </div>
            {/if}
          {/snippet}
        </DataTable>
        {#if ended.length < log.ended_total}
          <div class="actions">
            <Button data-testid="fasting-older" onclick={showOlder}>
              {t('fasting.showOlder', { count: log.ended_total - ended.length })}
            </Button>
          </div>
        {/if}
      {/if}
      <!-- Said once, because the app this counter was modelled on draws stages on its ring and
           this one deliberately does not: the absence is a decision, not a gap. -->
      <p class="aside" data-testid="fasting-no-stages">{t('fasting.noStages')}</p>
    </Panel>
  {/if}

  <p class="visually-hidden" aria-live="polite" data-testid="fasting-announcement">
    {announcement}
  </p>
</div>

<ConfirmDialog
  bind:open={editOpen}
  title={t('fasting.editTitle')}
  confirmLabel={t('common.save')}
  confirmVariant="primary"
  confirmDisabled={!editReady}
  {busy}
  testid="fasting-edit-dialog"
  onconfirm={saveEdit}
>
  {#if editing}
    <div class="dialog-fields">
      <TextField
        testid="fasting-edit-start"
        label={t('fasting.startedAt')}
        type="datetime-local"
        bind:value={editStart}
      />
      {#if editing.ended_at}
        <TextField
          testid="fasting-edit-end"
          label={t('fasting.endedAt')}
          type="datetime-local"
          bind:value={editEnd}
        />
      {/if}
      <TextField
        testid="fasting-edit-goal"
        label={t('fasting.goalHours')}
        type="numeric"
        suffix="h"
        hint={t('fasting.goalEmptyIsNone')}
        bind:value={editGoal}
      />
      <TextField testid="fasting-edit-note" label={t('fasting.note')} bind:value={editNote} />
    </div>
  {/if}
  {#if editFailure}
    <p class="failure" data-testid="fasting-edit-failure">{t(`error.${editFailure}`)}</p>
  {/if}
</ConfirmDialog>

<ConfirmDialog
  bind:open={removeOpen}
  title={t('fasting.removeTitle')}
  confirmLabel={t('fasting.remove')}
  {busy}
  testid="fasting-remove-dialog"
  onconfirm={confirmRemove}
>
  {#if removing}
    <p>{t('fasting.removeBody', { date: formatDateTime(removing.started_at) })}</p>
  {/if}
  {#if removeFailure}
    <p class="failure">{t(`error.${removeFailure}`)}</p>
  {/if}
</ConfirmDialog>

<style>
  /* A column stack, as the weight screen is, so a wide table scrolls inside its own wrapper
     instead of widening the page. */
  .screen {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }

  .running {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-6);
  }

  .side {
    display: flex;
    flex: 1 1 18rem;
    flex-direction: column;
    gap: var(--space-3);
    min-width: 0;
  }

  .goal {
    display: grid;
    gap: var(--space-2);
  }

  .field-label {
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .choices,
  .actions,
  .row-actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
  }

  .actions {
    margin-top: var(--space-3);
  }

  .row-actions {
    flex-wrap: nowrap;
    justify-content: flex-end;
  }

  .facts {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2) var(--space-6);
    margin: 0;
    font-size: var(--text-sm);
  }

  .facts dt {
    color: var(--text-muted);
  }

  .facts dd {
    margin: 0;
  }

  .other {
    margin-top: var(--space-3);
    max-width: 20rem;
  }

  .dialog-fields {
    display: grid;
    gap: var(--space-3);
  }

  .note {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .aside {
    margin: var(--space-3) 0 0;
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .failure {
    margin: 0;
    color: var(--danger);
    font-size: var(--text-sm);
  }
</style>
