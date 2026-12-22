<script lang="ts">
  /**
   * Garmin Connect on the Data screen: signing in, the second factor, "Sync now", what the last
   * sync stored, and logging out.
   *
   * The password is typed here, sent once, and cleared from the field the moment the server has
   * answered, whatever the answer: the server hands it to the library and keeps nothing (ADR
   * 0020), and a page that kept it in memory would be one more place it lived.
   *
   * In offline mode the panel says so and offers nothing else. Sync controls are hidden there,
   * not left to fail, as every network feature is.
   *
   * The sync itself runs on the server and reports on the job stream, so it carries on when this
   * screen is left. `lib/jobs.ts` owns the stream; this panel only says what to show.
   */
  import {
    ApiError,
    cancelGarminSync,
    garminSecondFactor,
    garminSignIn,
    garminSignOut,
    garminStatus,
    garminSync,
  } from '../lib/api'
  import type { GarminStatus, GarminSyncResult, JobState } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import ConfirmDialog from '../lib/components/ConfirmDialog.svelte'
  import Icon from '../lib/components/Icon.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import ProgressBar from '../lib/components/ProgressBar.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import { formatDate, formatDateTime, formatNumber, t } from '../lib/i18n/index.svelte'
  import { followJobs, type JobFollower } from '../lib/jobs'

  const { onsynced }: { onsynced?: () => void } = $props()

  const KIND = 'garmin_sync'
  const TONES: Record<GarminStatus['state'], 'neutral' | 'success' | 'warning' | 'danger'> = {
    never: 'neutral',
    ok: 'success',
    cancelled: 'neutral',
    rate_limited: 'warning',
    unreachable: 'warning',
    auth_rejected: 'danger',
  }

  let status = $state<GarminStatus | null>(null)
  let job = $state<JobState | null>(null)
  let email = $state('')
  let password = $state('')
  let code = $state('')
  /** The sign-in waiting for its code. Lost on a reload, and then the user signs in again. */
  let pending = $state<string | null>(null)
  let sending = $state(false)
  let starting = $state(false)
  let failure = $state<string | null>(null)
  let confirmingSignOut = $state(false)
  let signingOut = $state(false)
  let follower: JobFollower | null = null
  let loaded = false

  const running = $derived(job?.state === 'running')
  const result = $derived(
    job?.state === 'finished' ? (job.result as unknown as GarminSyncResult | null) : null,
  )
  const daysStored = $derived(
    result ? result.days.daily_summary + result.days.sleep + result.days.hrv : 0,
  )
  // A refused login leaves the token file on disk, so the account still counts as connected; the
  // way out is the same form, and the panel shows it rather than a Sync button that cannot work.
  const needsSignIn = $derived(
    status !== null && (!status.connected || status.state === 'auth_rejected'),
  )
  const canSignIn = $derived(email.trim().length > 2 && password.length > 0 && !sending)
  const canSendCode = $derived(code.trim().length > 0 && !sending)

  function codeOf(error: unknown): string {
    return error instanceof ApiError ? error.code : 'request_failed'
  }

  async function readStatus(): Promise<void> {
    try {
      const answer = await garminStatus()
      status = answer
      if (answer.job) job = answer.job
      if (!answer.waiting_for_code) pending = null
      if (answer.job?.state === 'running' && !follower) follow()
    } catch (error: unknown) {
      failure = codeOf(error)
    }
  }

  function follow(): void {
    follower?.stop()
    follower = followJobs({
      onjob: (state) => {
        if (state.kind === KIND) job = state
      },
      onend: () => {
        follower = null
        void readStatus().then(() => {
          if (job?.state === 'finished') onsynced?.()
        })
      },
    })
  }

  $effect(() => {
    if (!loaded) {
      loaded = true
      void readStatus()
    }
    return () => {
      follower?.stop()
      follower = null
    }
  })

  async function signIn(event: SubmitEvent): Promise<void> {
    event.preventDefault()
    if (!canSignIn) return
    sending = true
    failure = null
    try {
      const answer = await garminSignIn(email.trim(), password)
      pending = answer.second_factor ? answer.login : null
      code = ''
      if (!answer.second_factor) await readStatus()
    } catch (error: unknown) {
      failure = codeOf(error)
    } finally {
      // Whatever Garmin said, the password has done its one job.
      password = ''
      sending = false
    }
  }

  async function sendCode(event: SubmitEvent): Promise<void> {
    event.preventDefault()
    if (!canSendCode || pending === null) return
    sending = true
    failure = null
    try {
      await garminSecondFactor(pending, code.trim())
      await readStatus()
    } catch (error: unknown) {
      failure = codeOf(error)
    } finally {
      // A refused or expired code ends that sign-in on the server; the form starts again.
      pending = null
      code = ''
      sending = false
    }
  }

  async function syncNow(): Promise<void> {
    starting = true
    failure = null
    try {
      job = await garminSync()
      follow()
    } catch (error: unknown) {
      // The schedule got there first: follow that sync instead of calling it a failure.
      if (codeOf(error) === 'job_running') await readStatus()
      else failure = codeOf(error)
    } finally {
      starting = false
    }
  }

  async function cancel(): Promise<void> {
    failure = null
    try {
      await cancelGarminSync()
    } catch (error: unknown) {
      failure = codeOf(error)
    }
  }

  async function signOut(): Promise<void> {
    signingOut = true
    failure = null
    try {
      status = await garminSignOut()
      job = null
      confirmingSignOut = false
    } catch (error: unknown) {
      failure = codeOf(error)
    } finally {
      signingOut = false
    }
  }

  function when(value: string | null): string {
    return value ? formatDateTime(value) : '–'
  }
</script>

<Panel
  title={t('data.garmin.title')}
  description={t('data.garmin.intro')}
  testid="garmin-panel"
  busy={running}
>
  {#if status?.offline}
    <p class="hint" data-testid="garmin-offline">{t('data.garmin.offline')}</p>
  {:else if status}
    {#if status.connected}
      <!--
        The state as a badge with its reason beside it, and the times as plain labelled facts,
        as the backup schedule shows its own: a state is not a measurement, and a full date in
        `StatRow`'s figure type wrapped onto two lines even at 1366.
      -->
      <div data-testid="garmin-status">
        <p class="state">
          <Badge tone={TONES[status.state]}>{t(`data.garmin.states.${status.state}`)}</Badge>
          {#if status.state !== 'never' && status.state !== 'ok' && status.code}
            <span
              class={status.state === 'auth_rejected' ? 'failure-inline' : ''}
              data-testid="garmin-account-state"
            >
              {t(`error.${status.code}`)}
            </span>
          {/if}
        </p>
        <dl class="when">
          <div>
            <dt>{t('data.garmin.lastRun')}</dt>
            <dd>{when(status.last_run_at)}</dd>
          </div>
          <div>
            <dt>{t('data.garmin.nextDue')}</dt>
            <dd>
              {status.next_due ? formatDateTime(status.next_due) : t('data.garmin.notScheduled')}
            </dd>
          </div>
        </dl>
      </div>
    {/if}

    {#if needsSignIn && pending === null}
      <form class="form" data-testid="garmin-sign-in" onsubmit={signIn}>
        <TextField
          testid="garmin-email"
          label={t('data.garmin.email')}
          bind:value={email}
          autocomplete="email"
        />
        <TextField
          testid="garmin-password"
          type="password"
          label={t('data.garmin.password')}
          bind:value={password}
          autocomplete="current-password"
        />
        <div class="action">
          <Button type="submit" variant="primary" data-testid="garmin-sign-in-button" disabled={!canSignIn}>
            {sending ? t('data.garmin.signingIn') : t('data.garmin.signIn')}
          </Button>
        </div>
      </form>
      <p class="hint">{t('data.garmin.passwordNote')}</p>
    {/if}

    {#if pending !== null}
      <form class="form" data-testid="garmin-code" onsubmit={sendCode}>
        <TextField
          testid="garmin-code-field"
          label={t('data.garmin.code')}
          bind:value={code}
          autocomplete="one-time-code"
        />
        <div class="action">
          <Button type="submit" variant="primary" data-testid="garmin-code-button" disabled={!canSendCode}>
            {sending ? t('data.garmin.signingIn') : t('data.garmin.sendCode')}
          </Button>
        </div>
      </form>
      <p class="hint">{t('data.garmin.codeHint')}</p>
    {/if}

    {#if status.connected && !needsSignIn}
      {#if running && job}
        <div class="progress" data-testid="garmin-progress">
          <ProgressBar
            label={t('data.garmin.progress')}
            value={job.done}
            target={job.total ?? 0}
            figures={job.total
              ? `${formatNumber(job.done)} / ${formatNumber(job.total)}`
              : formatNumber(job.done)}
          />
          <Button variant="quiet" data-testid="garmin-cancel" onclick={cancel}>
            <Icon name="close" />
            {t('data.garmin.cancel')}
          </Button>
        </div>
        <p class="hint">{t('data.garmin.runningNote')}</p>
      {:else}
        <div class="action buttons">
          <Button variant="primary" data-testid="garmin-sync" disabled={starting} onclick={syncNow}>
            <Icon name="refresh" />
            {t('data.garmin.syncNow')}
          </Button>
        </div>
      {/if}

      <ul class="streams" data-testid="garmin-streams">
        {#each status.streams as stream (stream.stream)}
          <li>
            <span>{t(`data.garmin.streams.${stream.stream}`)}</span>
            <span class="figure">
              {stream.through ? formatDate(stream.through) : t('data.garmin.notYet')}
            </span>
          </li>
        {/each}
      </ul>
      <p class="hint">{t('data.garmin.streamsNote', { days: status.backfill_days })}</p>
    {/if}

    {#if result}
      <div class="tally" data-testid="garmin-result">
        <Badge tone="success">
          {t('data.garmin.resultActivities', { count: result.activities.imported })}
        </Badge>
        {#if result.activities.duplicate}
          <Badge>{t('data.garmin.resultDuplicates', { count: result.activities.duplicate })}</Badge>
        {/if}
        {#if result.activities.unsupported || result.activities.error}
          <Badge tone="warning">
            {t('data.garmin.resultSkipped', {
              count: result.activities.unsupported + result.activities.error,
            })}
          </Badge>
        {/if}
        <Badge tone="info">{t('data.garmin.resultDays', { count: daysStored })}</Badge>
      </div>
    {/if}

    {#if job && (job.state === 'failed' || job.state === 'cancelled') && job.code}
      <p class={job.state === 'failed' ? 'failure' : 'hint'} data-testid="garmin-ended">
        {t(`error.${job.code}`)}
      </p>
    {/if}

    {#if failure}
      <p class="failure" data-testid="garmin-failure">{t(`error.${failure}`)}</p>
    {/if}

    <p class="hint">{t('data.garmin.unofficial')}</p>

    {#if status.connected && !running}
      <div class="sign-out">
        <Button
          variant="quiet"
          data-testid="garmin-sign-out"
          onclick={() => {
            failure = null
            confirmingSignOut = true
          }}
        >
          {t('data.garmin.signOut')}
        </Button>
      </div>
    {/if}
  {/if}
</Panel>

<ConfirmDialog
  bind:open={confirmingSignOut}
  title={t('data.garmin.signOutTitle')}
  confirmLabel={t('data.garmin.signOutConfirm')}
  confirmVariant="danger"
  busy={signingOut}
  onconfirm={signOut}
  testid="garmin-sign-out-dialog"
>
  <p>{t('data.garmin.signOutBody')}</p>
</ConfirmDialog>

<style>
  .state {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    align-items: center;
    margin: 0;
    font-size: var(--text-sm);
  }

  .failure-inline {
    color: var(--danger);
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

  .form {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr));
    gap: var(--space-3);
    align-items: end;
    margin-top: var(--space-3);
  }

  .action {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
  }

  .buttons {
    margin-top: var(--space-3);
  }

  .hint,
  .failure {
    margin: var(--space-2) 0 0;
    font-size: var(--text-sm);
  }

  .hint {
    color: var(--text-muted);
  }

  .failure {
    color: var(--danger);
  }

  .figure {
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
  }

  .progress {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: var(--space-3);
    align-items: end;
    margin-top: var(--space-3);
  }

  .streams {
    margin: var(--space-3) 0 0;
    padding: 0;
    list-style: none;
    display: grid;
    gap: var(--space-1);
    max-width: 24rem;
    font-size: var(--text-sm);
  }

  .streams li {
    display: flex;
    justify-content: space-between;
    gap: var(--space-3);
  }

  .tally {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin-top: var(--space-3);
  }

  .sign-out {
    margin-top: var(--space-3);
  }
</style>
