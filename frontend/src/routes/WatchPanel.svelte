<script lang="ts">
  /**
   * Importing from a watch the desktop has already mounted.
   *
   * The watch speaks MTP, which means it gets no drive letter on Windows and no mount point of
   * its own on Linux until a desktop service makes one. So the application cannot present a list
   * of devices: it is handed a folder. The suggestions below are folders that really do hold
   * `GARMIN/Activity`, offered to save typing, and **an empty list is an ordinary answer** -- a
   * watch held by a file manager is invisible to the server, so this panel never says "no watch
   * connected", which is a claim nobody here can make.
   *
   * Nothing is ever written to the watch. That is the server's promise and its tests', not this
   * panel's, but it is why the panel can offer the action at all, and the hint says so.
   */
  import { ApiError, importFromWatch, watchFolders } from '../lib/api'
  import type { ImportReport, WatchFolders } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import Icon from '../lib/components/Icon.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import { formatNumber, t } from '../lib/i18n/index.svelte'
  import { importReason } from '../lib/importReasons'

  /** Called after an import that changed something, so the screen above can re-read its counts. */
  let { onimported }: { onimported?: () => void } = $props()

  let folders = $state<WatchFolders | null>(null)
  let folder = $state('')
  let importing = $state(false)
  let report = $state<ImportReport | null>(null)
  let failure = $state<string | null>(null)
  let loaded = false

  /** The same tones the upload panel uses: a duplicate is not a failure, it is the design. */
  const TONES = {
    imported: 'success',
    duplicate: 'info',
    unsupported: 'warning',
    error: 'danger',
  } as const

  $effect(() => {
    if (loaded) return
    loaded = true
    watchFolders()
      .then((answer) => {
        folders = answer
        // The folder last imported from is the likely answer again, so it is filled in rather
        // than merely listed. A suggestion is only filled in when there is nothing remembered.
        if (!folder) folder = answer.last_used || (answer.suggestions[0] ?? '')
      })
      .catch(() => {
        folders = { suggestions: [], last_used: '' }
      })
  })

  const canImport = $derived(folder.trim().length > 0 && !importing)

  async function run() {
    if (!canImport) return
    importing = true
    failure = null
    report = null
    try {
      report = await importFromWatch(folder.trim())
      if (report.imported > 0) onimported?.()
      const answer = await watchFolders()
      folders = answer
    } catch (error: unknown) {
      failure = error instanceof ApiError ? error.code : 'request_failed'
    } finally {
      importing = false
    }
  }

  function choose(suggestion: string) {
    folder = suggestion
  }
</script>

<Panel
  title={t('data.watchTitle')}
  description={t('data.watchIntro')}
  testid="watch-panel"
  busy={importing}
>
  <div class="row">
    <TextField
      testid="watch-folder"
      label={t('data.watchFolder')}
      bind:value={folder}
      placeholder={t('data.watchFolderHint')}
    />
    <div class="action">
      <Button data-testid="watch-import" disabled={!canImport} onclick={run}>
        <Icon name="upload" />
        {importing ? t('data.watchWorking') : t('data.watchImport')}
      </Button>
    </div>
  </div>

  {#if folders}
    {#if folders.suggestions.length}
      <p class="hint">{t('data.watchFound')}</p>
      <ul class="suggestions" data-testid="watch-suggestions">
        {#each folders.suggestions as suggestion (suggestion)}
          <li>
            <button type="button" onclick={() => choose(suggestion)}>{suggestion}</button>
          </li>
        {/each}
      </ul>
    {:else}
      <!--
        Not "no watch connected": this process cannot see a watch a file manager is holding, and
        on Windows an MTP device has no path at all. The honest sentence says where to look.
      -->
      <p class="hint" data-testid="watch-nothing-found">{t('data.watchNothingFound')}</p>
    {/if}
  {/if}

  <p class="hint">{t('data.watchReadOnly')}</p>

  {#if failure}
    <p class="failure" data-testid="watch-failure">{t(`error.${failure}`)}</p>
  {/if}

  {#if report}
    <div class="tally" data-testid="watch-tally">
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
    <ul class="results" data-testid="watch-results">
      {#each report.files as file (file.filename + file.result + (file.detail ?? ''))}
        <li>
          <span class="file">{file.filename}</span>
          <Badge tone={TONES[file.result]}>{t(`data.import.${file.result}`)}</Badge>
          {#if file.detail}<span class="detail">{importReason(file.detail)}</span>{/if}
        </li>
      {/each}
    </ul>
  {/if}
</Panel>

<style>
  .row {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr));
    gap: var(--space-3);
    align-items: end;
  }

  .action {
    display: flex;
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
  }

  .suggestions button:hover {
    background: var(--bg-hover);
  }

  .tally {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin-top: var(--space-3);
  }

  .results {
    margin: var(--space-3) 0 0;
    padding: 0;
    list-style: none;
    display: grid;
    gap: var(--space-2);
  }

  .results li {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
    min-width: 0;
  }

  .detail {
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .file {
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
</style>
