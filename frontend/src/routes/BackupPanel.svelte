<script lang="ts">
  /**
   * The second half of the Data screen: the backup folder, writing a backup, and putting one back.
   *
   * The restore path has a harder job than the export's. An export asks for one consent; a
   * restore asks someone to recognise a file. So the confirmation is not a warning, it is a
   * *summary*: the date and time it was made, the version that made it, how many rows it holds
   * and that its checksums have been checked. That is what lets a person notice they are about
   * to put back last month's file instead of yesterday's.
   */
  import {
    ApiError,
    inspectBackup,
    listBackups,
    restoreBackup,
    uploadBackup,
    writeBackup,
    type BackupFile,
    type BackupFolder,
    type BackupSummary,
    type BackupWritten,
    type RestoreResult,
  } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import ConfirmDialog from '../lib/components/ConfirmDialog.svelte'
  import DataTable, { type Column, type Row } from '../lib/components/DataTable.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import StatRow from '../lib/components/StatRow.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import { formatBytes, formatDateTime, formatNumber, t } from '../lib/i18n/index.svelte'
  import { passwordProblem } from '../lib/password'
  import OpenFolder from './OpenFolder.svelte'

  let { onrestored }: { onrestored?: () => void } = $props()

  let folder = $state<BackupFolder | null>(null)
  let failure = $state<string | null>(null)

  let password = $state('')
  let passwordAgain = $state('')
  let confirmingWrite = $state(false)
  let writing = $state(false)
  let written = $state<BackupWritten | null>(null)
  let writeFailure = $state<string | null>(null)

  let chosen = $state<BackupFile | null>(null)
  let restorePassword = $state('')
  let summary = $state<BackupSummary | null>(null)
  // Separate from `summary`, so Cancel really cancels. Driving the dialog from `summary !== null`
  // left the summary behind when the dialog closed itself, and the panel then believed a restore
  // was still pending.
  let confirmingRestore = $state(false)
  let inspecting = $state<string | null>(null)
  /**
   * One failure for the restore panel, whichever of its three actions produced it.
   *
   * Four separate ones chained with `??` meant a *stale* one won: after a refused upload, asking
   * to restore an encrypted backup without its password still read "this file is not a backup",
   * which sends someone to fix the wrong thing. Each action clears it as it begins, so what is on
   * screen is always the last thing that was tried.
   */
  let restorePanelFailure = $state<string | null>(null)
  let restoring = $state(false)
  let restored = $state<RestoreResult | null>(null)

  let uploading = $state(false)
  let uploaded = $state<BackupFile | null>(null)
  let uploadRenamed = $state(false)

  /**
   * Anything in flight locks the whole panel.
   *
   * Not decoration: a second restore started while the first is still swapping the database file
   * under the running process is the one way to lose data here, and the dialog still closes on
   * Escape while it is busy.
   */
  const busy = $derived(writing || restoring || uploading || inspecting !== null)

  /**
   * The failure to show in the panel, if any.
   *
   * A failure the restore dialog is already showing is not repeated underneath it: the dialog is
   * modal, so the same sentence would appear twice and only one of them would be reachable. The
   * write panel shows `writeFailure` itself; the two panels never borrow each other's errors.
   */
  const loose = $derived(confirmingRestore ? null : restorePanelFailure)

  const passwordError = $derived.by(() => {
    const problem = passwordProblem(password, passwordAgain)
    if (problem === 'mismatch') return t('data.backupPasswordMismatch')
    if (problem === 'short') return t('data.backupPasswordShort')
    return ''
  })
  const sealed = $derived(password.length > 0 || passwordAgain.length > 0)

  /**
   * A folder a sync client mirrors takes an encrypted backup or none.
   *
   * The server refuses an unencrypted write there with `cloud_needs_password`, so without this
   * the screen would offer a button that cannot succeed and explain itself only after it had
   * been pressed. The reason is shown beside the folder, naming the service, because the
   * detection is a guess and the only way out is to choose a different folder.
   */
  const mustSeal = $derived(folder?.synchronised_by != null)

  /** The one folder, if any, that holds listed backups kept outside the configured one. */
  const elsewhere = $derived((folder?.files ?? []).find((f) => f.directory)?.directory ?? '')

  /*
   * Whether the list is mixed, which decides whether the rows are marked at all.
   *
   * A per-row mark answers "which ones", and that is only a question when the answer is some of
   * them. A user whose backup folder has been mirrored from the start can easily have every
   * listed file in the other folder -- each undo and each pre-migration copy went there, and an
   * unencrypted one into the mirrored folder is refused -- and then the mark is on every row and
   * says nothing. The sentence under the table says it once instead, in its own words.
   */
  const anyHere = $derived((folder?.files ?? []).some((f) => !f.directory))
  const mixed = $derived(elsewhere !== '' && anyHere)

  /*
   * `mustSeal` also rewrites the field's own label and hint. "Password (optional)" and "leave
   * both empty to write the backup unencrypted" are both false in a mirrored folder, and they
   * sat directly under the sentence saying a password is required, above a button that was
   * off: three statements about the same thing, one of them true.
   */
  const canWrite = $derived(
    !busy && (mustSeal ? sealed && passwordError === '' : !sealed || passwordError === ''),
  )

  async function refresh() {
    try {
      folder = await listBackups()
      failure = null
    } catch (error: unknown) {
      failure = error instanceof ApiError ? error.code : 'request_failed'
    }
  }

  $effect(() => {
    void refresh()
  })

  const columns: Column[] = $derived([
    { key: 'filename', label: t('data.backupFile'), sub: mixed ? 'elsewhere' : undefined },
    { key: 'created', label: t('data.backupCreated') },
    { key: 'protection', label: t('data.backupProtection') },
    { key: 'size', label: t('data.backupSize'), numeric: true },
  ])

  const rows: Row[] = $derived(
    (folder?.files ?? []).map((file) => ({
      filename: file.filename,
      created: formatDateTime(file.created_at),
      protection: file.encrypted ? t('data.backupEncrypted') : t('data.backupPlain'),
      size: formatBytes(file.size_bytes),
      // A phrase per row, the folder itself named once under the table. Repeating a full path
      // on every row it applies to would be louder than the rows it does not.
      elsewhere: file.directory ? t('data.backupElsewhereRow') : '',
    })),
  )

  function askToWrite() {
    written = null
    writeFailure = null
    confirmingWrite = true
  }

  async function confirmWrite() {
    writing = true
    writeFailure = null
    try {
      written = await writeBackup({
        password: sealed ? password : '',
        // Sent from here and nowhere else: it states that the dialog above was seen.
        acknowledged: true,
      })
      password = ''
      passwordAgain = ''
      confirmingWrite = false
      await refresh()
    } catch (error: unknown) {
      writeFailure = error instanceof ApiError ? error.code : 'request_failed'
    } finally {
      writing = false
    }
  }

  async function inspect(file: BackupFile) {
    inspecting = file.filename
    restorePanelFailure = null
    restored = null
    uploaded = null
    chosen = file
    try {
      // Only a file that is encrypted gets the password. The box is one box and the list is many
      // files, so a password typed for one of them must not travel to another: the server uses it
      // for the safety copy as well, and that copy is the undo.
      summary = await inspectBackup({
        filename: file.filename,
        password: file.encrypted ? restorePassword : '',
        // The row's own folder. Two files can share a name across the two folders -- a sync
        // client writes the configured one, so nothing this application does prevents it -- and
        // the file described here has to be the file the row stands for.
        elsewhere: file.directory !== null,
      })
      confirmingRestore = true
    } catch (error: unknown) {
      summary = null
      confirmingRestore = false
      restorePanelFailure = error instanceof ApiError ? error.code : 'request_failed'
    } finally {
      inspecting = null
    }
  }

  async function confirmRestore() {
    if (!chosen) return
    restoring = true
    restorePanelFailure = null
    try {
      restored = await restoreBackup({
        filename: chosen.filename,
        password: chosen.encrypted ? restorePassword : '',
        acknowledged: true,
        elsewhere: chosen.directory !== null,
      })
      summary = null
      confirmingRestore = false
      restorePassword = ''
      await refresh()
      // The table of row counts sits on this same screen, so leaving it on the replaced
      // database's figures would put a visible contradiction next to the result.
      onrestored?.()
    } catch (error: unknown) {
      restorePanelFailure = error instanceof ApiError ? error.code : 'request_failed'
    } finally {
      restoring = false
    }
  }

  async function send(event: Event) {
    const input = event.currentTarget as HTMLInputElement
    const file = input.files?.[0]
    if (!file) return
    uploading = true
    restorePanelFailure = null
    uploaded = null
    restored = null
    try {
      const result = await uploadBackup(file)
      uploaded = result
      // The server never overwrites, so a taken name lands under a new one. Saying so is what
      // stops someone inspecting the name they picked and reading the older file instead.
      uploadRenamed = result.filename !== file.name
      await refresh()
    } catch (error: unknown) {
      restorePanelFailure = error instanceof ApiError ? error.code : 'request_failed'
    } finally {
      uploading = false
      // So the same file can be chosen twice in a row.
      input.value = ''
    }
  }
</script>

<Panel title={t('data.backupWriteTitle')} description={t('data.backupWriteIntro')}>
  {#if failure}
    <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
  {:else if !folder}
    <LoadingState label={t('state.loading')} />
  {:else}
    <p class="where" data-testid="backups-folder">
      {t('data.backupFolder')}
      <code>{folder.directory}</code>
      <OpenFolder which="backups" testid="open-backups-folder" />
    </p>

    {#if folder.synchronised_by}
      <p class="where" data-testid="backups-synchronised">
        {t('data.backupFolderSynchronised', { service: folder.synchronised_by })}
      </p>
    {/if}

    <div class="controls">
      <TextField
        bind:value={password}
        label={mustSeal ? t('data.backupPasswordRequired') : t('data.backupPassword')}
        type="password"
        autocomplete="new-password"
        disabled={busy}
        error={passwordError}
        hint={passwordError
          ? ''
          : mustSeal
            ? t('data.backupPasswordHintRequired')
            : t('data.backupPasswordHint')}
        testid="backup-password"
      />
      <TextField
        bind:value={passwordAgain}
        label={t('data.backupPasswordAgain')}
        type="password"
        autocomplete="new-password"
        disabled={busy}
        testid="backup-password-again"
      />
    </div>

    <Button variant="primary" disabled={!canWrite} onclick={askToWrite} data-testid="backup-write">
      {writing ? t('data.backupWriting') : t('data.backupWrite')}
    </Button>

    {#if written}
      <div class="result" data-testid="backup-written">
        <p class="filename">
          <span class="label">{t('data.written')}</span>
          <code>{written.filename}</code>
          <Badge tone={written.encrypted ? 'success' : 'warning'}>
            {written.encrypted ? t('data.backupEncrypted') : t('data.backupPlain')}
          </Badge>
        </p>
        <StatRow
          stats={[
            { label: t('data.tableRows'), value: formatNumber(written.total_rows) },
            { label: t('data.backupSize'), value: formatBytes(written.size_bytes) },
          ]}
        />
      </div>
    {/if}

    {#if writeFailure && !confirmingWrite}
      <ErrorState title={t('state.errorTitle')} message={t(`error.${writeFailure}`)} />
    {/if}
  {/if}
</Panel>

<Panel title={t('data.backupRestoreTitle')} description={t('data.backupRestoreIntro')}>
  {#if folder}
    <!--
      A label, not a button: a file picker cannot be opened from script without a real activation.
      The input is visually hidden rather than display:none so it keeps its place in the tab
      order - a control reachable only with a mouse fails the keyboard rule.
    -->
    <label class="upload" class:disabled={busy}>
      <input
        type="file"
        accept=".ogibackup"
        disabled={busy}
        onchange={send}
        data-testid="backup-upload"
      />
      <span>{uploading ? t('data.backupUploading') : t('data.backupUpload')}</span>
    </label>
    <p class="hint">{t('data.backupUploadHint')}</p>

    {#if uploaded}
      <div class="result" data-testid="backup-uploaded">
        <p class="filename">
          <span class="label">{t('data.backupUploaded')}</span>
          <code>{uploaded.filename}</code>
        </p>
        {#if uploadRenamed}
          <p class="hint">{t('data.backupUploadRenamed')}</p>
        {/if}
      </div>
    {/if}

    {#if restored}
      <div class="result" data-testid="backup-restored">
        <p>
          {t('data.backupRestored', {
            rows: formatNumber(restored.total_rows),
            tables: formatNumber(Object.keys(restored.tables).length),
          })}
        </p>
        {#if restored.safety_backup}
          <p class="filename">
            <span class="label">{t('data.backupRestoredSafety')}</span>
            <code>{restored.safety_backup}</code>
          </p>
          <!--
            Shown only when the copy is not where the rest of this screen says backups are. The
            backup folder was synchronised and this copy had no password, so it went under the
            data directory instead; a filename alone would send the user looking in the wrong
            place for the one file that undoes what they just did.
          -->
          {#if restored.safety_backup_directory}
            <p class="note" data-testid="backup-safety-elsewhere">
              {t('data.backupRestoredSafetyElsewhere')}
              <code>{restored.safety_backup_directory}</code>
            </p>
          {/if}
        {/if}
        <!--
          Every other screen is still showing rows from the database that no longer exists. Saying
          so and offering the reload is the honest answer; leaving stale figures on screen is not.
        -->
        <p class="stale">{t('data.backupRestoredReload')}</p>
        <Button variant="secondary" onclick={() => location.reload()} data-testid="backup-reload">
          {t('data.backupReload')}
        </Button>
      </div>
    {/if}

    {#if loose}
      <ErrorState title={t('state.errorTitle')} message={t(`error.${loose}`)} />
    {/if}

    {#if folder.files.length === 0}
      <p class="hint" data-testid="backups-empty">{t('data.backupEmpty')}</p>
    {:else}
      {#if folder.files.some((file) => file.encrypted)}
        <!--
          Only when the folder actually holds an encrypted backup. Asking for a password that
          cannot be needed is how an interface teaches people to type one without reading.
        -->
        <div class="chooser">
          <TextField
            bind:value={restorePassword}
            label={t('data.backupPasswordOf')}
            type="password"
            autocomplete="current-password"
            hint={t('data.backupPasswordOfHint')}
            disabled={busy}
            testid="restore-password"
          />
        </div>
      {/if}
      <!--
        Named, because the Data screen holds more than one table and a test that reaches for
        "the first row on the page" was reaching for this one only as long as it was the only
        one. Adding the import history above it silently changed what that meant.
      -->
      <div data-testid="backup-list">
        <DataTable
          {columns}
          {rows}
          caption={t('data.backupRestoreTitle')}
          actionsLabel={t('data.backupRestore')}
        >
          {#snippet actions(row: Row)}
            <Button
              variant="quiet"
              disabled={busy}
              onclick={() => inspect(folder!.files.find((f) => f.filename === row.filename)!)}
              data-testid="backup-inspect"
            >
              {inspecting === row.filename ? t('state.loading') : t('data.backupRestoreOpen')}
            </Button>
          {/snippet}
        </DataTable>
      </div>

      <!--
        The folder named once, under the table, rather than on every row that is in it. There is
        at most one of these, so repeating a whole path per row would shout louder than the rows
        it does not apply to -- and a column of its own would cost width this table has not got.
      -->
      {#if elsewhere}
        <p class="note" data-testid="backups-elsewhere">
          {t(mixed ? 'data.backupElsewhereNote' : 'data.backupAllElsewhereNote', {
            directory: elsewhere,
          })}
        </p>
      {/if}
    {/if}
  {/if}
</Panel>

<ConfirmDialog
  bind:open={confirmingWrite}
  title={sealed ? t('data.backupConfirmSealedTitle') : t('data.backupConfirmPlainTitle')}
  confirmLabel={writing
    ? t('data.backupWriting')
    : sealed
      ? t('data.backupConfirmSealedAccept')
      : t('data.backupConfirmPlainAccept')}
  confirmVariant={sealed ? 'primary' : 'danger'}
  busy={writing}
  onconfirm={confirmWrite}
  testid="backup-dialog"
>
  {#if sealed}
    <p><strong>{t('data.backupConfirmSealedLost')}</strong></p>
    <p>{t('data.backupConfirmSealedKeep')}</p>
  {:else}
    <p><strong>{t('data.backupConfirmPlainNotEncrypted')}</strong></p>
    <p>{t('data.backupConfirmPlainGps')}</p>
    <p>{t('data.backupConfirmPlainYours')}</p>
  {/if}
  {#if writeFailure}
    <p class="failure">{t(`error.${writeFailure}`)}</p>
  {/if}
</ConfirmDialog>

<ConfirmDialog
  bind:open={confirmingRestore}
  title={t('data.backupSummaryTitle')}
  confirmLabel={restoring ? t('data.backupRestoring') : t('data.backupSummaryAccept')}
  busy={restoring}
  onconfirm={confirmRestore}
  testid="restore-dialog"
>
  {#if summary}
    <!--
      The file's own name first. The modal covers the row that was clicked, and two backups made
      in the same minute differ by nothing else on screen, so without this the dialog cannot be
      checked against what was meant.
    -->
    <p class="filename">
      <code data-testid="restore-filename">{summary.filename}</code>
      <Badge tone={summary.encrypted ? 'success' : 'warning'}>
        {summary.encrypted ? t('data.backupEncrypted') : t('data.backupPlain')}
      </Badge>
    </p>
    <StatRow
      stats={[
        { label: t('data.tableRows'), value: formatNumber(summary.total_rows) },
        { label: t('data.tables'), value: formatNumber(Object.keys(summary.tables).length) },
      ]}
    />
    <p data-testid="restore-summary">
      {t('data.backupSummaryOf', {
        when: formatDateTime(summary.created_at),
        version: summary.app_version,
      })}
    </p>
    <p>{t('data.backupSummaryChecked')}</p>
    {#if folder && summary.schema_version < folder.schema_version}
      <p data-testid="restore-migration">
        {t('data.backupSummaryOlder', {
          version: summary.schema_version,
          now: folder.schema_version,
        })}
      </p>
    {/if}
    <p><strong>{t('data.backupSummaryReplaces')}</strong></p>
  {/if}
  {#if restorePanelFailure}
    <p class="failure">{t(`error.${restorePanelFailure}`)}</p>
  {/if}
</ConfirmDialog>

<style>
  .controls {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-4);
    margin-bottom: var(--space-4);
  }

  /*
   * Equal shares rather than content width. Each field sized itself to its own contents, and
   * only one of the two carries a hint, so the pair looked deliberate side by side at 1366 and
   * mismatched the moment they stacked at 768 -- one line wide, the next half of it. The longer
   * hint a synchronised folder shows made it obvious; the behaviour was always there.
   */
  .controls > :global(.field) {
    flex: 1 1 14rem;
    min-width: 0;
  }

  .chooser {
    margin: var(--space-4) 0;
    max-width: 320px;
  }

  .upload {
    display: inline-flex;
    align-items: center;
    cursor: pointer;
  }

  .upload.disabled {
    cursor: not-allowed;
    opacity: 0.6;
  }

  /* Visually hidden, not display:none: the input keeps its place in the tab order. */
  .upload input {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
    border: 0;
  }

  .upload span {
    min-height: 32px;
    display: inline-flex;
    align-items: center;
    padding: 0 var(--space-4);
    border: var(--border-width) solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--bg-raised);
    font-size: var(--text-sm);
    font-weight: var(--weight-strong);
  }

  .upload input:focus-visible + span {
    outline: var(--focus-width) solid var(--accent);
    outline-offset: var(--focus-offset);
  }

  .upload:hover span {
    background: var(--bg-hover);
  }

  .result {
    margin-top: var(--space-4);
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: var(--space-2);
  }

  .filename {
    margin: 0;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--space-2);
    font-size: var(--text-sm);
  }

  /*
   * A sentence, not a field. `.filename`'s label style is uppercase and letter-spaced, which is
   * right for a two-word caption beside a value and unreadable for a whole explanation: at
   * 1366 px it filled the line edge to edge in small capitals. This reads as prose, and the path
   * inside it breaks rather than pushing the panel wider -- a Windows data directory is far
   * longer than the one this was first measured with.
   */
  .note {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--text-muted);
    max-width: 68ch;
  }

  .note code {
    overflow-wrap: anywhere;
  }

  .filename .label {
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: var(--tracking-wide);
    font-size: var(--text-xs);
  }

  .where,
  .hint {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .where {
    margin-bottom: var(--space-4);
  }

  .hint {
    margin-top: var(--space-2);
    font-size: var(--text-xs);
  }

  .stale {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--warning);
  }

  code {
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    color: var(--text);
    word-break: break-all;
  }

  .failure {
    margin: 0;
    color: var(--danger);
  }
</style>
