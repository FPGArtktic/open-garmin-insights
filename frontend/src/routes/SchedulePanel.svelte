<script lang="ts">
  /**
   * The scheduled backup: whether it runs, what it is doing, and the password it needs.
   *
   * A panel of its own rather than more lines in `BackupPanel`, which is already the longest
   * file on this screen. The two answer different questions: that one is about a backup a person
   * is making right now, this one is about the backups made while nobody is watching.
   *
   * **The password is the whole reason this is careful.** Writing a backup by hand asks for a
   * password and forgets it. A schedule cannot: it runs at four in the morning with nobody at
   * the keyboard, so the password has to be somewhere it can be read from. That somewhere is the
   * operating system's keyring and nowhere else, and because the application keeps a secret only
   * after being told it may, the dialog below is a condition of the feature rather than a
   * courtesy.
   *
   * Two measurements against the running application shape what is on screen:
   *
   * - The schedule notices a stored password at its **next attempt**, which for a schedule that
   *   has never run is about twenty seconds later. So between storing a password and the
   *   schedule saying so there is a window in which the two halves of this panel would otherwise
   *   contradict each other: "a password is stored" beside "the scheduled backup needs a
   *   password". `catchingUp` is that window, and it is said out loud instead.
   * - While a backup is being written the state is `running` and `code` still holds the problem
   *   that was just fixed. `scheduleProblem` in `api.ts` is what keeps that stale code from
   *   being read out as a current one.
   */
  import {
    ApiError,
    forgetBackupPassword,
    getBackupPassword,
    getMeta,
    getSettings,
    saveSettings,
    scheduleBlocked,
    scheduleProblem,
    setBackupPassword,
    type BackupPasswordState,
    type ScheduleStatus,
  } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import ConfirmDialog from '../lib/components/ConfirmDialog.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import { formatDateTime, t } from '../lib/i18n/index.svelte'
  import { passwordProblem } from '../lib/password'

  let status = $state<ScheduleStatus | null>(null)
  let stored = $state<BackupPasswordState | null>(null)
  let schedule = $state('off')
  let loaded = $state(false)
  let failure = $state<string | null>(null)

  let password = $state('')
  let passwordAgain = $state('')
  let asking = $state(false)
  let saving = $state(false)
  let dialogFailure = $state<string | null>(null)
  let forgetting = $state(false)
  let reminding = $state(false)

  const busy = $derived(saving || forgetting)

  const passwordError = $derived.by(() => {
    const problem = passwordProblem(password, passwordAgain)
    if (problem === 'mismatch') return t('data.backupPasswordMismatch')
    if (problem === 'short') return t('data.backupPasswordShort')
    return ''
  })

  /** A password that is typed, matching and long enough. Empty is not a password here. */
  const usable = $derived(password.length > 0 && passwordError === '')

  /** The problem the schedule has right now, or `null`. Never a code left over from a fixed one. */
  const problem = $derived(scheduleProblem(status))

  /** Whether the schedule is stopped, code or no code. `failed` keeps its reason in `detail`. */
  const blocked = $derived(scheduleBlocked(status))

  /**
   * The password is stored but the schedule has not looked yet.
   *
   * Measured: about twenty seconds for a schedule that has never run, and until the next due
   * time for one that has. Without this the panel states two true facts that read as a
   * contradiction, and the user cannot tell which of the two to believe.
   */
  const catchingUp = $derived(
    stored?.stored === true && (problem === 'no_password' || problem === 'keyring_locked'),
  )

  /**
   * One re-read when the schedule's own next attempt falls due -- not a poll.
   *
   * Without it the panel is a photograph: it would still say "the schedule needs a password"
   * after one had been stored, and a schedule set to daily on a mirrored folder would read
   * "waiting" for ever instead of reaching `needs_password`, so the user would never learn the
   * one thing they have to do. The timer is armed from `next_due`, which the payload already
   * carries, so there is exactly one request per thing that actually happens, it is cancelled
   * when the panel goes away, and an idle screen still makes none.
   */
  /**
   * How many times in a row the panel has re-read while the due time was already past.
   *
   * A due time in the past means the schedule is mid-attempt: it moves `next_due` forward again
   * once the attempt is over. Measured end to end -- turn the schedule on over a mirrored
   * folder, let it block, store a password, let it write -- the panel makes **four** requests in
   * all and none while idle, because a write takes about a second. But "about a second" is a
   * property of a small database, and a long write is exactly when a 1.5-second retry would
   * stop being one request per thing that happens. So the catch-up reads are counted and
   * capped; after that the screen waits for the user rather than asking again.
   */
  let catchUps = 0

  $effect(() => {
    const due = status?.next_due
    if (!due || schedule === 'off') return
    const remaining = new Date(due).getTime() - Date.now()
    if (remaining <= 0 && catchUps >= 5) return
    // A floor, because a due time already past would otherwise re-read with no delay at all,
    // and a moment's grace lets the schedule finish the attempt before being asked what it did.
    const wait = Math.max(remaining, 0) + 1500
    const timer = setTimeout(() => {
      catchUps = remaining <= 0 ? catchUps + 1 : 0
      void refresh()
    }, wait)
    return () => clearTimeout(timer)
  })

  /** A dialog that is closed keeps nothing: a typed password must not survive Cancel. */
  $effect(() => {
    if (!asking) {
      password = ''
      passwordAgain = ''
    }
  })

  /** The keyring itself cannot be used, so there is nothing to offer. */
  const noKeyring = $derived(stored !== null && stored.state !== 'ready')

  async function refresh() {
    try {
      const [meta, settings_, password_] = await Promise.all([
        getMeta(),
        getSettings(),
        getBackupPassword(),
      ])
      status = meta.schedule
      schedule = settings_.backup_schedule
      stored = password_
      failure = null
    } catch (error) {
      failure = error instanceof ApiError ? error.code : 'error'
    } finally {
      loaded = true
    }
  }

  $effect(() => {
    void refresh()
  })

  async function changeSchedule(value: string) {
    const previous = schedule
    schedule = value
    try {
      // The answer is what the server stored. Reading the choice back out of `meta.schedule`
      // instead would read the *loop's* copy, which may not have woken yet, and the select
      // would snap back to "never" over a saved "daily".
      const saved = await saveSettings({ backup_schedule: value })
      schedule = saved.backup_schedule
      await refresh()
      schedule = saved.backup_schedule
    } catch (error) {
      schedule = previous
      failure = error instanceof ApiError ? error.code : 'error'
    }
  }

  function ask() {
    dialogFailure = null
    asking = true
  }

  async function store() {
    if (!usable) return
    saving = true
    dialogFailure = null
    try {
      stored = await setBackupPassword({ password, consent: true })
      asking = false
      // Cleared on success only. A refused attempt keeps what was typed, so a password rejected
      // for being too short does not have to be typed again from nothing.
      password = ''
      passwordAgain = ''
      await refresh()
    } catch (error) {
      dialogFailure = error instanceof ApiError ? error.code : 'error'
    } finally {
      saving = false
    }
  }

  async function forget() {
    forgetting = true
    failure = null
    try {
      stored = await forgetBackupPassword()
      await refresh()
    } catch (error) {
      failure = error instanceof ApiError ? error.code : 'error'
    } finally {
      forgetting = false
    }
  }

  const options = $derived([
    { value: 'off', label: t('data.scheduleOff') },
    { value: 'daily', label: t('data.scheduleDaily') },
    { value: 'weekly', label: t('data.scheduleWeekly') },
  ])
</script>

<Panel title={t('data.scheduleTitle')} description={t('data.scheduleIntro')}>
  {#if failure}
    <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
  {/if}

  {#if loaded}
    <div class="controls">
      <SelectField
        label={t('data.scheduleEvery')}
        value={schedule}
        {options}
        disabled={busy}
        onchange={(value) => void changeSchedule(value)}
        testid="schedule-every"
      />
    </div>

    {#if status && status.state !== 'off'}
      <!--
        While `catchingUp` the state is known to be stale: the password is stored and the
        schedule has not looked yet. Showing it anyway put "Cannot run" beside "the password is
        stored", two true statements that read as a contradiction, so the badge says what is
        actually happening instead. The tone follows the *state*, not the code, because `failed`
        carries its reason in a `detail` the API strips and was therefore painted as healthy.
      -->
      <p class="state" data-testid="schedule-state">
        <Badge tone={catchingUp ? 'info' : blocked ? 'warning' : 'success'}>
          {catchingUp
            ? t('data.scheduleCatchingUpBadge')
            : t(`data.scheduleState.${status.state}`)}
        </Badge>
        {#if catchingUp}
          <span data-testid="schedule-catching-up">{t('data.scheduleCatchingUp')}</span>
        {:else if problem}
          <span data-testid="schedule-problem">{t(`error.${problem}`)}</span>
        {/if}
      </p>

      <!--
        Plain labelled facts rather than a `StatRow`. These are timestamps, not measurements, and
        `StatRow` gives its values the size and weight of a figure worth reading off a chart --
        which a full date is not. It also bottom-aligns values so that *labels* of different
        heights line up, so a date long enough to wrap pushed its neighbours' dashes down to its
        second line. At 768 in Polish every one of these wrapped.
      -->
      <dl class="when" data-testid="schedule-when">
        <div>
          <dt>{t('data.scheduleNextDue')}</dt>
          <dd>{status.next_due ? formatDateTime(status.next_due) : '–'}</dd>
        </div>
        <div>
          <dt>{t('data.scheduleLastRun')}</dt>
          <dd>{status.last_run ? formatDateTime(status.last_run) : '–'}</dd>
        </div>
        <div>
          <dt>{t('data.scheduleRuns')}</dt>
          <dd>{t('data.scheduleRunCount', { count: status.runs })}</dd>
        </div>
      </dl>
    {/if}

    <h3>{t('data.schedulePasswordTitle')}</h3>

    {#if stored === null}
      <!--
        The keyring could not be asked at all -- the request failed, and the error above says so.
        Deliberately nothing here: "no password is stored" would be a claim about the keyring
        that this screen is in no position to make, and it is the claim that would send someone
        to store a password they already have.
      -->
    {:else if noKeyring}
      <!--
        Not an error state: nothing has failed. This computer has no keyring, or it is locked, so
        the one place a password may be kept is unavailable and the offer is not made rather than
        made and then refused. Scheduled backups to a mirrored folder simply cannot run here, and
        saying which of the two it is tells the user whether unlocking something would help.
      -->
      <p class="note" data-testid="schedule-no-keyring">
        {t(`error.${stored?.state === 'locked' ? 'keyring_locked' : 'keyring_unavailable'}`)}
      </p>
    {:else if stored?.stored}
      <p class="note" data-testid="schedule-password-stored">
        <Badge tone="success">{t('data.schedulePasswordStored')}</Badge>
        {t('data.schedulePasswordStoredWhere')}
      </p>
      <div class="actions">
        <Button variant="secondary" disabled={busy} onclick={ask} data-testid="schedule-change">
          {t('data.schedulePasswordChange')}
        </Button>
        <Button variant="danger" disabled={busy} onclick={forget} data-testid="schedule-forget">
          {forgetting ? t('data.schedulePasswordForgetting') : t('data.schedulePasswordForget')}
        </Button>
        <Button
          variant="quiet"
          disabled={busy}
          onclick={() => (reminding = true)}
          data-testid="schedule-reminder"
        >
          {t('data.schedulePasswordReminder')}
        </Button>
      </div>
    {:else}
      <p class="note" data-testid="schedule-password-absent">{t('data.schedulePasswordAbsent')}</p>
      <Button variant="primary" disabled={busy} onclick={ask} data-testid="schedule-remember">
        {t('data.schedulePasswordRemember')}
      </Button>
    {/if}
  {/if}
</Panel>

<ConfirmDialog
  bind:open={asking}
  title={t('data.schedulePasswordTitle')}
  confirmLabel={saving ? t('data.schedulePasswordStoring') : t('data.schedulePasswordStore')}
  confirmVariant="primary"
  busy={saving}
  confirmDisabled={!usable}
  onconfirm={store}
  testid="schedule-password-dialog"
>
  <!--
    What storing it means, before it is stored. Four plain statements, in the order someone needs
    them: where it goes, what that lets happen, that it can be taken back, and the one that
    cannot be undone -- that a password nobody remembers makes every encrypted backup
    unreadable, by design and with no way around it.
  -->
  <p><strong>{t('data.scheduleConsentKeyring')}</strong></p>
  <p>{t('data.scheduleConsentWhy')}</p>
  <p>{t('data.scheduleConsentWithdraw')}</p>
  <p>{t('data.scheduleConsentLost')}</p>

  <div class="fields">
    <TextField
      bind:value={password}
      label={t('data.schedulePasswordLabel')}
      type="password"
      autocomplete="new-password"
      disabled={saving}
      error={passwordError}
      hint={passwordError ? '' : t('data.schedulePasswordHint')}
      testid="schedule-password"
    />
    <TextField
      bind:value={passwordAgain}
      label={t('data.backupPasswordAgain')}
      type="password"
      autocomplete="new-password"
      disabled={saving}
      testid="schedule-password-again"
    />
  </div>

  {#if dialogFailure}
    <p class="failure" data-testid="schedule-password-failure">{t(`error.${dialogFailure}`)}</p>
  {/if}
</ConfirmDialog>

<ConfirmDialog
  bind:open={reminding}
  title={t('data.schedulePasswordReminder')}
  confirmLabel={t('data.schedulePrint')}
  confirmVariant="primary"
  onconfirm={() => window.print()}
  testid="schedule-reminder-dialog"
  printable
>
  <!--
    A reminder to store the password somewhere, never the password itself. It is printed from a
    page that was never given it: the field is cleared on success and the server never returns
    it, so there is nothing here to leak onto paper.
  -->
  <p>{t('data.scheduleReminderIntro')}</p>
  <p>{t('data.scheduleReminderWhere')}</p>
  <p><strong>{t('data.scheduleReminderNever')}</strong></p>
</ConfirmDialog>

<style>
  .controls {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-4);
    align-items: flex-start;
  }

  .state {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    align-items: center;
    /* Its own line, not jammed against the select above it: they are two different facts. */
    margin: var(--space-3) 0 0;
    font-size: var(--text-sm);
  }

  .when {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2) var(--space-6);
    margin: var(--space-3) 0 0;
    font-size: var(--text-sm);
  }

  .when div {
    display: flex;
    gap: var(--space-2);
    align-items: baseline;
  }

  .when dt {
    color: var(--text-muted);
  }

  .when dd {
    margin: 0;
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
  }

  h3 {
    margin: var(--space-5) 0 0;
    font-size: var(--text-sm);
    font-weight: var(--weight-strong);
  }

  .note {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    align-items: center;
    margin: 0;
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
  }

  .fields {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
    margin-top: var(--space-2);
  }

  .failure {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--danger);
  }
</style>
