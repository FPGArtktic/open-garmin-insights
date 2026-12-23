<script lang="ts">
  /**
   * The Data screen: the plain export, and `BackupPanel` beside it for backup and restore.
   *
   * The warning is the feature of the half below. The backend refuses to write without
   * `acknowledged`, but a contract cannot show anybody anything, so the consequence is spelled
   * out here, in the dialog, before the file exists: not encrypted, every GPS position
   * including the ones at the front door, and not a backup.
   */
  import {
    ApiError,
    listExportTables,
    writeExport,
    type ExportResult,
    type ExportTableList,
  } from '../lib/api'
  import Button from '../lib/components/Button.svelte'
  import ConfirmDialog from '../lib/components/ConfirmDialog.svelte'
  import DataTable, { type Column, type Row } from '../lib/components/DataTable.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import StatRow from '../lib/components/StatRow.svelte'
  import { formatNumber, t } from '../lib/i18n/index.svelte'
  import BackupPanel from './BackupPanel.svelte'
  import CataloguePanel from './CataloguePanel.svelte'
  import GarminPanel from './GarminPanel.svelte'
  import ImportPanel from './ImportPanel.svelte'
  import SchedulePanel from './SchedulePanel.svelte'
  import WatchPanel from './WatchPanel.svelte'
  import OpenFolder from './OpenFolder.svelte'

  let tables = $state<ExportTableList | null>(null)
  let failure = $state<string | null>(null)
  let format = $state<'csv' | 'json'>('csv')
  // Empty means every table. A single table is the other thing the Data screen offers, and it
  // goes through exactly the same confirmation: one table of GPS positions is still GPS.
  let only = $state('')
  let confirming = $state(false)
  let writing = $state(false)
  let written = $state<ExportResult | null>(null)
  let writeFailure = $state<string | null>(null)

  $effect(() => {
    let current = true
    failure = null
    listExportTables()
      .then((answer) => {
        if (current) tables = answer
      })
      .catch((error: unknown) => {
        if (current) failure = error instanceof ApiError ? error.code : 'request_failed'
      })
    return () => {
      current = false
    }
  })

  const formatOptions = $derived([
    { value: 'csv', label: t('data.formatCsv') },
    { value: 'json', label: t('data.formatJson') },
  ])

  const scopeOptions = $derived([
    { value: '', label: t('data.scopeAll') },
    ...(tables?.tables ?? []).map((entry) => ({ value: entry.table, label: entry.table })),
  ])

  const columns: Column[] = $derived([
    { key: 'table', label: t('data.tableName') },
    { key: 'rows', label: t('data.tableRows'), numeric: true },
  ])

  const rows: Row[] = $derived(
    (tables?.tables ?? []).map((entry) => ({
      table: entry.table,
      rows: entry.rows === 0 ? t('data.emptyTable') : formatNumber(entry.rows),
    })),
  )

  /**
   * Reload the row counts.
   *
   * A restore replaces every row, and this table sits on the same screen as the result, so
   * leaving it on the old figures would contradict the sentence above it. Everything *outside*
   * this screen is still stale after a restore, which is why the panel also offers a reload.
   */
  async function reloadTables() {
    try {
      tables = await listExportTables()
      failure = null
    } catch (error: unknown) {
      failure = error instanceof ApiError ? error.code : 'request_failed'
    }
  }

  function ask() {
    written = null
    writeFailure = null
    confirming = true
  }

  async function confirm() {
    writing = true
    writeFailure = null
    try {
      written = await writeExport({
        format,
        tables: only ? [only] : [],
        acknowledged: true,
      })
      confirming = false
    } catch (error: unknown) {
      writeFailure = error instanceof ApiError ? error.code : 'request_failed'
    } finally {
      writing = false
    }
  }
</script>

<div class="screen">
  <!--
    The ways data gets in come first on this screen -- Garmin, then uploading, then the watch --
    and everything below them, the export, the backup and the schedule, is about data that is
    already here.
  -->
  <GarminPanel onsynced={reloadTables} />

  <ImportPanel onimported={reloadTables} />

  <WatchPanel onimported={reloadTables} />

  <!-- Also a way data gets in, though not the user's own: a public catalogue, read from a file. -->
  <CataloguePanel />

  <Panel title={t('data.exportTitle')} description={t('data.exportIntro')}>
    {#if failure}
      <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
    {:else if !tables}
      <LoadingState label={t('state.loading')} />
    {:else}
      <div class="controls">
        <SelectField
          bind:value={format}
          label={t('data.format')}
          options={formatOptions}
          testid="export-format"
        />
        <SelectField
          bind:value={only}
          label={t('data.scope')}
          options={scopeOptions}
          testid="export-scope"
        />
      </div>

      <p class="where" data-testid="exports-folder">
        {t('data.exportsFolder')}
        <code>{tables.directory}</code>
        <OpenFolder which="exports" testid="open-exports-folder" />
      </p>

      <div class="actions">
        <Button variant="primary" onclick={ask} data-testid="export">
          {only ? t('data.writeOne') : t('data.writeButton')}
        </Button>
      </div>

      {#if written}
        <div class="written" data-testid="written">
          <!--
            The file name is not a measurement, so it is not a stat. StatRow sets its values in
            large mono display type, which is right for a figure and wrong for a 46-character
            name: it wrapped across three lines and swallowed the panel. The two figures beside
            it really are figures, so they stay.
          -->
          <p class="filename">
            <span class="label">{t('data.written')}</span>
            <code>{written.filename}</code>
          </p>
          <StatRow
            stats={[
              // A label and a bare number, as every other figure in this interface is shown.
              // Putting the noun in the value as well reads as a stutter - "TABLES / 18
              // tables" - and would need a plural form to agree with the number in Polish for
              // no gain, since the label is already the noun.
              { label: t('data.tableRows'), value: formatNumber(written.total_rows) },
              { label: t('data.tables'), value: formatNumber(written.tables.length) },
            ]}
          />
          <p class="where">
            {t('data.writtenWhere')}
            <code>{written.directory}</code>
          </p>
        </div>
      {/if}

      {#if writeFailure && !confirming}
        <ErrorState title={t('state.errorTitle')} message={t(`error.${writeFailure}`)} />
      {/if}
    {/if}
  </Panel>

  <BackupPanel onrestored={reloadTables} />

<SchedulePanel />

  {#if tables}
    <Panel title={t('data.tables')}>
      <DataTable {columns} {rows} caption={t('data.tables')} />
    </Panel>
  {/if}
</div>

<ConfirmDialog
  bind:open={confirming}
  title={t('data.confirmTitle')}
  confirmLabel={writing ? t('data.working') : t('data.confirmAccept')}
  busy={writing}
  onconfirm={confirm}
  testid="export-dialog"
>
  <p><strong>{t('data.confirmNotEncrypted')}</strong></p>
  <p>{t('data.confirmGps')}</p>
  <p>{t('data.confirmNotBackup')}</p>
  <p>{t('data.confirmYours')}</p>
  {#if writeFailure}
    <p class="failure">{t(`error.${writeFailure}`)}</p>
  {/if}
</ConfirmDialog>

<style>
  .screen {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }

  .controls {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-4);
  }

  .actions {
    margin-top: var(--space-4);
  }

  .where code,
  .filename code {
    word-break: break-all;
  }

  .filename {
    margin: 0;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--space-2);
    font-size: var(--text-sm);
  }

  .filename .label {
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: var(--tracking-wide);
    font-size: var(--text-xs);
  }

  .written {
    margin-top: var(--space-4);
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }

  .where {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  code {
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    color: var(--text);
  }

  .failure {
    margin: 0;
    color: var(--danger);
  }
</style>
