<script lang="ts">
  /**
   * Uploading activity files, and the history of every upload before this one.
   *
   * Two panels rather than one, because they answer different questions. The first is "what did
   * the files I just dropped do", which is a report about this moment and is thrown away when
   * the page is closed. The second is "what has ever been uploaded", which outlives the tab and
   * is the only record of a file that was a duplicate or failed -- a file that became an
   * activity leaves a row in `activity`, and one that did not leaves nothing but its line in the
   * log.
   *
   * Dropping is not the only way in. A drop target that is the sole route shuts out anyone
   * working from the keyboard, so the same files can be chosen with a button, and the drop zone
   * is a label for that control rather than a `div` listening for mouse events.
   */
  import { ApiError, importActivities, importHistory } from '../lib/api'
  import type { ImportHistory, ImportReport } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import DataTable, { type Column } from '../lib/components/DataTable.svelte'
  import EmptyState from '../lib/components/EmptyState.svelte'
  import Icon from '../lib/components/Icon.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import { formatDateTime, formatNumber, t } from '../lib/i18n/index.svelte'

  /** Called after an upload that changed something, so the screen above can re-read its counts. */
  let { onimported }: { onimported?: () => void } = $props()

  let dragging = $state(false)
  let uploading = $state(false)
  let report = $state<ImportReport | null>(null)
  let failure = $state<string | null>(null)
  let history = $state<ImportHistory | null>(null)
  let input = $state<HTMLInputElement | null>(null)

  /**
   * The tone each outcome is shown in.
   *
   * A duplicate is **not** a failure: re-uploading is a no-op by design, and it is how somebody
   * recovers after copying the same folder twice. Showing it in the colour of an error would
   * teach people to worry about the one thing the importer handles perfectly.
   */
  const TONES = {
    imported: 'success',
    duplicate: 'info',
    unsupported: 'warning',
    error: 'danger',
  } as const

  /**
   * The reasons this application decides for itself, and so can say in either language.
   *
   * Anything else in `detail` is the words of a library that failed, and is shown as it came:
   * a diagnostic is worth more intact and in English than paraphrased into a sentence nobody
   * wrote. `t()` returns the key itself when a translation is missing, so a code is checked
   * against this list rather than against what `t()` gives back.
   */
  const REASONS = new Set([
    'not_a_fit_file',
    'not_an_activity_file',
    'no_start_time',
    'archive_unreadable',
    'archive_has_no_fit_file',
    'garmin_no_original_file',
  ])

  function reason(detail: string | null | undefined): string {
    if (!detail) return ''
    return REASONS.has(detail) ? t(`data.reason.${detail}`) : detail
  }

  async function reloadHistory(): Promise<void> {
    try {
      history = await importHistory()
    } catch {
      // The history is context, not the feature. An upload must still work when it cannot be
      // read, so a failure here leaves the panel empty rather than taking the screen down.
      history = null
    }
  }

  $effect(() => {
    void reloadHistory()
  })

  async function send(files: FileList | File[] | null): Promise<void> {
    const chosen = files ? [...files] : []
    if (!chosen.length || uploading) return
    uploading = true
    failure = null
    report = null
    try {
      report = await importActivities(chosen)
      await reloadHistory()
      if (report.imported > 0) onimported?.()
    } catch (error) {
      failure = error instanceof ApiError ? error.code : 'error'
    } finally {
      uploading = false
      // The same file chosen twice in a row fires no `change` event unless the control is
      // cleared, so a second attempt at the same file would do nothing at all.
      if (input) input.value = ''
    }
  }

  function onDrop(event: DragEvent): void {
    event.preventDefault()
    dragging = false
    void send(event.dataTransfer?.files ?? null)
  }

  // `$derived`, not a plain `const`: a bare array calls `t()` once when the component mounts and
  // keeps those words for ever, so switching the language left the headings in English while
  // every title around them changed. Nothing on screen may outlive the language it was written
  // in. `Data.svelte` builds its own columns the same way, a few lines further up the screen.
  const historyColumns: Column[] = $derived([
    { key: 'finished_at', label: t('data.importWhen') },
    { key: 'filename', label: t('data.importFile') },
    { key: 'result', label: t('data.importResult') },
    { key: 'detail', label: t('data.importDetail') },
  ])

  const historyRows = $derived(
    (history?.entries ?? []).map((entry) => ({
      finished_at: entry.finished_at ? formatDateTime(entry.finished_at) : '',
      filename: entry.filename ?? '',
      result: t(`data.import.${entry.result}`),
      detail: reason(entry.detail),
    })),
  )
</script>

<Panel title={t('data.importTitle')} description={t('data.importIntro')} testid="import">
  {#snippet actions()}
    {#if history && history.total > 0}
      <Badge>{t('data.importTotal', { count: formatNumber(history.total) })}</Badge>
    {/if}
  {/snippet}

  <!--
    A label, not a div: clicking it opens the file chooser and tabbing to it reaches the control
    inside, so the drop zone costs a keyboard user nothing. `dragover` has to be prevented or the
    browser navigates to the file instead of handing it over.
  -->
  <label
    class="drop"
    class:dragging
    ondragover={(event) => {
      event.preventDefault()
      dragging = true
    }}
    ondragleave={() => (dragging = false)}
    ondrop={onDrop}
    data-testid="drop-zone"
  >
    <input
      bind:this={input}
      type="file"
      multiple
      accept=".fit,.FIT,.zip,.ZIP"
      onchange={(event) => void send((event.currentTarget as HTMLInputElement).files)}
      data-testid="file-input"
      disabled={uploading}
    />
    <Icon name="upload" />
    <span>{uploading ? t('data.importWorking') : t('data.importDrop')}</span>
    <span class="hint">{t('data.importHint')}</span>
  </label>

  {#if failure}
    <p class="failure" data-testid="import-failure">{t(`error.${failure}`)}</p>
  {/if}

  {#if report}
    <div class="tally" data-testid="import-tally">
      <Badge tone={report.imported ? 'success' : 'neutral'}>
        {t('data.import.imported')}: {formatNumber(report.imported)}
      </Badge>
      <Badge tone={report.duplicates ? 'info' : 'neutral'}>
        {t('data.import.duplicate')}: {formatNumber(report.duplicates)}
      </Badge>
      <Badge tone={report.unsupported ? 'warning' : 'neutral'}>
        {t('data.import.unsupported')}: {formatNumber(report.unsupported)}
      </Badge>
      <Badge tone={report.errors ? 'danger' : 'neutral'}>
        {t('data.import.error')}: {formatNumber(report.errors)}
      </Badge>
    </div>
    <!--
      A list rather than a table, because every row carries a coloured outcome and this is the
      one place a reader scans for the two rows that went wrong among forty that did not. The
      history below is a table: there the outcome is one fact among four and the rows are read
      down a column.
    -->
    {#if report.files.length}
      <ul class="results" data-testid="import-results">
        {#each report.files as file (file.filename + file.result + (file.detail ?? ''))}
          <li>
            <span class="file">{file.filename}</span>
            <Badge tone={TONES[file.result]}>{t(`data.import.${file.result}`)}</Badge>
            {#if file.detail}<span class="detail">{reason(file.detail)}</span>{/if}
          </li>
        {/each}
      </ul>
    {:else}
      <p class="detail" data-testid="import-results">{t('data.importNothing')}</p>
    {/if}
  {/if}
</Panel>

<Panel title={t('data.historyTitle')} description={t('data.historyIntro')} testid="import-history">
  {#if historyRows.length}
    <div data-testid="history-table">
      <DataTable columns={historyColumns} rows={historyRows} caption={t('data.historyTitle')} />
    </div>
  {:else}
    <EmptyState title={t('data.historyNothing')} body={t('data.historyNothingBody')} testid="no-imports" />
  {/if}
</Panel>

<style>
  .drop {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-6);
    border: var(--border-width) dashed var(--border);
    border-radius: var(--radius);
    background: var(--bg-sunken);
    color: var(--text-muted);
    text-align: center;
    cursor: pointer;
  }

  .drop:hover,
  .drop:focus-within {
    border-color: var(--accent-border);
    color: var(--text);
  }

  .dragging {
    border-color: var(--accent);
    background: var(--accent-subtle);
    color: var(--accent);
  }

  .hint {
    font-size: var(--text-sm);
    color: var(--text-subtle);
  }

  /*
    The control is kept in the layout and reachable rather than `display: none`, which would take
    it out of the tab order and leave the drop zone unusable without a mouse.
  */
  .drop input {
    position: absolute;
    width: 1px;
    height: 1px;
    opacity: 0;
  }

  .tally {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin: var(--space-3) 0;
  }

  .results {
    list-style: none;
    margin: 0;
    padding: 0;
    max-height: 24rem;
    overflow-y: auto;
  }

  .results li {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-2) 0;
    border-bottom: var(--border-width) solid var(--border-subtle);
  }

  .results li:last-child {
    border-bottom: none;
  }

  .file {
    flex: 1 1 16rem;
    min-width: 0;
    overflow-wrap: anywhere;
  }

  .detail {
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .failure {
    margin: var(--space-3) 0 0;
    color: var(--danger);
  }
</style>
