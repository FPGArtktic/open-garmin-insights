<script lang="ts">
  /**
   * The product catalogue: an Open Food Facts dump the user downloaded, imported from a file on
   * this computer so products can be found by name or barcode without the internet.
   *
   * The import runs on the server in the background and reports on the job stream, so this panel
   * survives being left and reopened: a page opened halfway through asks the status endpoint,
   * sees a running import, and follows it from there. `lib/jobs.ts` owns the stream and closes
   * it; this panel only says what to show.
   *
   * The catalogue is not in a backup or a plain export, which is the owner's decision (ADR 0018),
   * so the panel says so where the import is started rather than leaving it to be discovered
   * after a restore.
   */
  import {
    ApiError,
    cancelCatalogueImport,
    catalogueStatus,
    checkCatalogueFile,
    clearCatalogue,
    importCatalogue,
  } from '../lib/api'
  import type { CatalogueDump, CatalogueImportResult, CatalogueStatus, JobState } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import ConfirmDialog from '../lib/components/ConfirmDialog.svelte'
  import Icon from '../lib/components/Icon.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import ProgressBar from '../lib/components/ProgressBar.svelte'
  import StatRow from '../lib/components/StatRow.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import { formatBytes, formatDateTime, formatNumber, t } from '../lib/i18n/index.svelte'
  import { followJobs, type JobFollower } from '../lib/jobs'

  const KIND = 'catalogue_import'
  const REASONS = ['no_barcode', 'no_name', 'implausible', 'incomplete'] as const

  let status = $state<CatalogueStatus | null>(null)
  let path = $state('')
  let checked = $state<CatalogueDump | null>(null)
  let job = $state<JobState | null>(null)
  let checking = $state(false)
  let starting = $state(false)
  let failure = $state<string | null>(null)
  let confirmingRemove = $state(false)
  let removing = $state(false)
  let follower: JobFollower | null = null
  let loaded = false

  const running = $derived(job?.state === 'running')
  const result = $derived(
    job?.state === 'finished' ? (job.result as unknown as CatalogueImportResult | null) : null,
  )
  const refused = $derived(
    result ? REASONS.reduce((sum, reason) => sum + (result.refused[reason] ?? 0), 0) : 0,
  )
  const canStart = $derived(path.trim().length > 0 && !running && !starting && !checking)

  function code(error: unknown): string {
    return error instanceof ApiError ? error.code : 'request_failed'
  }

  async function readStatus(): Promise<void> {
    try {
      const answer = await catalogueStatus()
      status = answer
      // The status endpoint has the final word on a job: the stream may have ended before the
      // last change reached it, and a job that ended before the stream opened is not repeated.
      if (answer.job) job = answer.job
      if (!path) path = answer.last_file || (answer.suggestions[0] ?? '')
      if (answer.job?.state === 'running' && !follower) follow()
    } catch (error: unknown) {
      failure = code(error)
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
        void readStatus()
      },
    })
  }

  $effect(() => {
    if (!loaded) {
      loaded = true
      void readStatus()
    }
    // Leaving the screen closes the stream; the import itself carries on on the server.
    return () => {
      follower?.stop()
      follower = null
    }
  })

  async function check(): Promise<void> {
    if (!path.trim()) return
    checking = true
    failure = null
    checked = null
    try {
      checked = await checkCatalogueFile(path.trim())
    } catch (error: unknown) {
      failure = code(error)
    } finally {
      checking = false
    }
  }

  async function start(): Promise<void> {
    if (!canStart) return
    starting = true
    failure = null
    try {
      job = await importCatalogue(path.trim())
      follow()
    } catch (error: unknown) {
      failure = code(error)
    } finally {
      starting = false
    }
  }

  async function cancel(): Promise<void> {
    failure = null
    try {
      // The stream reports the moment the import has stopped; nothing to do here but ask.
      await cancelCatalogueImport()
    } catch (error: unknown) {
      failure = code(error)
    }
  }

  async function remove(): Promise<void> {
    removing = true
    failure = null
    try {
      await clearCatalogue()
      confirmingRemove = false
      job = null
      await readStatus()
    } catch (error: unknown) {
      failure = code(error)
    } finally {
      removing = false
    }
  }
</script>

<Panel
  title={t('data.catalogue.title')}
  description={t('data.catalogue.intro')}
  testid="catalogue-panel"
  busy={running}
>
  {#if status}
    <div data-testid="catalogue-status">
      <StatRow
        stats={[
          { label: t('data.catalogue.products'), value: formatNumber(status.products) },
          {
            label: t('data.catalogue.importedAt'),
            value: status.imported_at ? formatDateTime(status.imported_at) : '–',
            tone: status.imported_at ? 'default' : 'muted',
          },
        ]}
      />
    </div>
  {/if}

  <div class="row">
    <TextField
      testid="catalogue-path"
      label={t('data.catalogue.path')}
      bind:value={path}
      placeholder={t('data.catalogue.pathHint')}
    />
    <div class="action">
      <Button data-testid="catalogue-check" disabled={!canStart} onclick={check}>
        {checking ? t('data.catalogue.checking') : t('data.catalogue.check')}
      </Button>
      <Button variant="primary" data-testid="catalogue-import" disabled={!canStart} onclick={start}>
        <Icon name="upload" />
        {t('data.catalogue.import')}
      </Button>
    </div>
  </div>

  {#if status?.suggestions.length && !running}
    <p class="hint">{t('data.catalogue.found')}</p>
    <ul class="suggestions" data-testid="catalogue-suggestions">
      {#each status.suggestions as suggestion (suggestion)}
        <li>
          <button type="button" onclick={() => (path = suggestion)}>{suggestion}</button>
        </li>
      {/each}
    </ul>
  {/if}

  {#if checked && !running}
    <p class="checked" data-testid="catalogue-checked">
      <span>{t('data.catalogue.rows')}: <strong>{formatNumber(checked.rows)}</strong></span>
      <span>{t('data.catalogue.size')}: <strong>{formatBytes(checked.size_bytes)}</strong></span>
    </p>
  {/if}

  {#if running && job}
    <div class="progress" data-testid="catalogue-progress">
      <ProgressBar
        label={t('data.catalogue.progress')}
        value={job.done}
        target={job.total ?? 0}
        figures={job.total
          ? `${formatNumber(job.done)} / ${formatNumber(job.total)}`
          : formatNumber(job.done)}
      />
      <Button variant="quiet" data-testid="catalogue-cancel" onclick={cancel}>
        <Icon name="close" />
        {t('data.catalogue.cancel')}
      </Button>
    </div>
    <p class="hint">{t('data.catalogue.runningNote')}</p>
  {/if}

  {#if result}
    <div class="tally" data-testid="catalogue-result">
      <!-- Products, repeats and skipped rows add up to the rows in the file; updated is a part
           of the products, so it comes last and is not one of the three. -->
      <Badge tone="success">{t('data.catalogue.resultProducts')}: {formatNumber(result.products)}</Badge>
      {#if result.duplicates}
        <Badge>{t('data.catalogue.resultDuplicates')}: {formatNumber(result.duplicates)}</Badge>
      {/if}
      <Badge tone={refused ? 'warning' : 'neutral'}>
        {t('data.catalogue.resultRefused')}: {formatNumber(refused)}
      </Badge>
      <Badge tone={result.replaced ? 'info' : 'neutral'}>
        {t('data.catalogue.resultReplaced')}: {formatNumber(result.replaced)}
      </Badge>
    </div>
    {#if refused}
      <ul class="reasons" data-testid="catalogue-refused">
        {#each REASONS as reason (reason)}
          <li>
            <span>{t(`data.catalogue.reason.${reason}`)}</span>
            <span class="figure">{formatNumber(result.refused[reason] ?? 0)}</span>
          </li>
        {/each}
      </ul>
    {/if}
  {/if}

  {#if job && (job.state === 'failed' || job.state === 'cancelled') && job.code}
    <p class={job.state === 'failed' ? 'failure' : 'hint'} data-testid="catalogue-ended">
      {t(`error.${job.code}`)}
    </p>
  {/if}

  {#if failure}
    <p class="failure" data-testid="catalogue-failure">{t(`error.${failure}`)}</p>
  {/if}

  <p class="hint">{t('data.catalogue.notInBackup')}</p>
  <p class="hint">{t('data.catalogue.nameLanguage')}</p>
  <p class="hint attribution" data-testid="catalogue-attribution">{t('nutrition.offAttribution')}</p>

  {#if status && status.products > 0 && !running}
    <div class="remove">
      <Button
        variant="quiet"
        data-testid="catalogue-remove"
        onclick={() => {
          failure = null
          confirmingRemove = true
        }}
      >
        <Icon name="trash" />
        {t('data.catalogue.remove')}
      </Button>
    </div>
  {/if}
</Panel>

<ConfirmDialog
  bind:open={confirmingRemove}
  title={t('data.catalogue.removeTitle')}
  confirmLabel={t('data.catalogue.removeConfirm')}
  confirmVariant="danger"
  busy={removing}
  onconfirm={remove}
  testid="catalogue-remove-dialog"
>
  <p>{t('data.catalogue.removeBody')}</p>
</ConfirmDialog>

<style>
  .row {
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

  .hint,
  .failure,
  .checked {
    margin: var(--space-2) 0 0;
    font-size: var(--text-sm);
  }

  .hint {
    color: var(--text-muted);
  }

  .failure {
    color: var(--danger);
  }

  .checked {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-4);
  }

  .checked strong,
  .figure {
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
  }

  .suggestions {
    margin: var(--space-1) 0 0;
    padding: 0;
    list-style: none;
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
  }

  .suggestions button {
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    padding: var(--space-1) var(--space-2);
    border: var(--border-width) solid var(--border);
    border-radius: var(--radius);
    background: var(--bg-sunken);
    color: var(--text);
    cursor: pointer;
    word-break: break-all;
    text-align: left;
  }

  .suggestions button:hover {
    background: var(--bg-hover);
  }

  .progress {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: var(--space-3);
    align-items: end;
    margin-top: var(--space-3);
  }

  .tally {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin-top: var(--space-3);
  }

  .reasons {
    margin: var(--space-2) 0 0;
    padding: 0;
    list-style: none;
    display: grid;
    gap: var(--space-1);
    max-width: 24rem;
    font-size: var(--text-sm);
  }

  .reasons li {
    display: flex;
    justify-content: space-between;
    gap: var(--space-3);
  }

  .remove {
    margin-top: var(--space-3);
  }
</style>
