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
    saveSettings,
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
  import StatRow from '../lib/components/StatRow.svelte'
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

  /** The keyring itself cannot be used, so there is nothing to offer. */
  const noKeyring = $derived(stored !== null && stored.state !== 'ready')

  async function refresh() {
    try {
      const [meta, password_] = await Promise.all([getMeta(), getBackupPassword()])
      status = meta.schedule
      schedule = meta.schedule?.schedule ?? 'off'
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
      await saveSettings({ backup_schedule: value })
      // The endpoint wakes the schedule, so what it is doing has already changed.
      await refresh()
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
      <p class="state" data-testid="schedule-state">
        <Badge tone={problem && !catchingUp ? 'warning' : 'success'}>
          {t(`data.scheduleState.${status.state}`)}
        </Badge>
        {#if catchingUp}
          <span data-testid="schedule-catching-up">{t('data.scheduleCatchingUp')}</span>
        {:else if problem}
          <span data-testid="schedule-problem">{t(`error.${problem}`)}</span>
        {/if}
      </p>

      <StatRow
        stats={[
          {
            label: t('data.scheduleNextDue'),
            value: status.next_due ? formatDateTime(status.next_due) : '–',
          },
          {
            label: t('data.scheduleLastRun'),
            value: status.last_run ? formatDateTime(status.last_run) : '–',
          },
          {
            label: t('data.scheduleRuns'),
            value: t('data.scheduleRunCount', { count: status.runs }),
          },
        ]}
      />
    {/if}

    <h3>{t('data.schedulePasswordTitle')}</h3>

    {#if noKeyring}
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
  busy={saving || !usable}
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
    margin: 0;
    font-size: var(--text-sm);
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
