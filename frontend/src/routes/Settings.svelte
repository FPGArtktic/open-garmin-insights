<script lang="ts">
  /**
   * What the application is set to, as opposed to what it holds.
   *
   * Only what something reads. A screen full of switches that do nothing is worse than a short
   * screen: it reads as a promise. So the sync interval, the backfill window, the Claude backend
   * and `backup_encrypt_local` -- a field nothing in the application looks at -- are not here,
   * and the schedule stays on the Data screen beside the backups it writes.
   *
   * Two kinds of control, and they behave differently on purpose. A select or a switch is a
   * finished choice the moment it moves, so it saves itself. A typed path or a number is not
   * finished until the user says so, and can be wrong in ways the server has to judge, so it
   * waits for a button and can come back with a reason.
   */
  import {
    ApiError,
    getMeta,
    listBackups,
    getSettings,
    saveSettings,
    type BackupFolder,
    type Meta,
    type Settings,
  } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import Toggle from '../lib/components/Toggle.svelte'
  import { getLanguage, LANGUAGES, t, type Language } from '../lib/i18n/index.svelte'
  import { chooseLanguage, chooseUnits } from '../lib/preferences'
  import { getUnits, UNIT_SYSTEMS, type UnitSystem } from '../lib/units.svelte'

  let meta = $state<Meta | null>(null)
  let settings = $state<Settings | null>(null)
  let folder = $state<BackupFolder | null>(null)
  let failure = $state('')
  let loading = $state(true)

  // The typed fields, held apart from `settings` so that what is on screen and what is saved can
  // differ -- which is the whole point of a field that waits for a button.
  let backupDir = $state('')
  let backupKeep = $state('')
  let backupError = $state('')
  let backupSaving = $state(false)
  let backupSaved = $state(false)

  let copied = $state(false)

  const dirty = $derived(
    settings !== null &&
      (backupDir !== settings.backup_dir || backupKeep !== String(settings.backup_keep)),
  )

  async function load() {
    try {
      const [readMeta, readSettings] = await Promise.all([getMeta(), getSettings()])
      meta = readMeta
      settings = readSettings
      backupDir = readSettings.backup_dir
      backupKeep = String(readSettings.backup_keep)
      failure = ''
      void refreshFolder()
    } catch (error) {
      failure = error instanceof ApiError ? error.code : 'unexpected_error'
    } finally {
      loading = false
    }
  }

  /** Where backups actually land, and whether a sync client mirrors it. */
  async function refreshFolder() {
    try {
      folder = await listBackups()
    } catch {
      folder = null
    }
  }

  async function saveBackupFolder() {
    const keep = Number.parseInt(backupKeep, 10)
    if (!Number.isFinite(keep) || keep < 1 || keep > 365) {
      // Caught here rather than sent, because the endpoint would answer `422 invalid` for a
      // number out of range and `invalid` is the one message that tells the user nothing.
      backupError = 'backup_keep'
      return
    }
    backupSaving = true
    backupError = ''
    backupSaved = false
    try {
      settings = await saveSettings({ backup_dir: backupDir.trim(), backup_keep: keep })
      backupDir = settings.backup_dir
      backupKeep = String(settings.backup_keep)
      backupSaved = true
      await refreshFolder()
    } catch (error) {
      backupError = error instanceof ApiError ? error.code : 'unexpected_error'
    } finally {
      backupSaving = false
    }
  }

  async function setOffline(value: boolean) {
    const was = settings
    try {
      settings = await saveSettings({ offline: value })
    } catch {
      settings = was
    }
  }

  async function copyAddress() {
    if (!meta) return
    try {
      await navigator.clipboard.writeText(meta.mcp_endpoint)
      copied = true
      setTimeout(() => (copied = false), 2000)
    } catch {
      copied = false
    }
  }

  $effect(() => {
    void load()
  })
</script>

<div class="screen">
  <!-- No heading of its own: `AppShell` already writes the screen's name, and every other
       screen leaves it to do that. Two "Settings" headings in a row is one too many. -->
  {#if loading}
    <LoadingState label={t('state.loading')} rows={4} />
  {:else if failure}
    <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
  {:else if settings && meta}
    <Panel title={t('settings.interfaceTitle')} description={t('settings.interfaceNote')}>
      <div class="pair">
        <SelectField
          label={t('settings.language')}
          hint={t('settings.languageHint')}
          value={getLanguage()}
          testid="settings-language"
          options={LANGUAGES.map((code) => ({ value: code, label: t(`language.${code}`) }))}
          onchange={(value) => chooseLanguage(value as Language)}
        />
        <SelectField
          label={t('settings.units')}
          hint={t('settings.unitsHint')}
          value={getUnits()}
          testid="settings-units"
          options={UNIT_SYSTEMS.map((system) => ({
            value: system,
            label: t(`unitSystem.${system}`),
          }))}
          onchange={(value) => chooseUnits(value as UnitSystem)}
        />
      </div>
    </Panel>

    <Panel title={t('settings.runningTitle')}>
      <Toggle
        label={t('settings.offline')}
        description={t('settings.offlineDescription')}
        checked={settings.offline}
        onchange={setOffline}
      />
      <p class="note" data-testid="settings-offline-note">{t('settings.offlineNote')}</p>
    </Panel>

    <Panel title={t('settings.backupTitle')} description={t('settings.backupNote')}>
      <div class="pair">
        <TextField
          label={t('settings.backupDir')}
          hint={t('settings.backupDirHint')}
          bind:value={backupDir}
          testid="settings-backup-dir"
          error={backupError && backupError !== 'backup_keep' ? t(`error.${backupError}`) : ''}
        />
        <TextField
          label={t('settings.backupKeep')}
          hint={t('settings.backupKeepHint')}
          type="number"
          bind:value={backupKeep}
          testid="settings-backup-keep"
          error={backupError === 'backup_keep' ? t('settings.backupKeepHint') : ''}
        />
      </div>

      <div class="actions">
        <Button variant="primary" disabled={!dirty || backupSaving} onclick={saveBackupFolder}>
          {t('settings.save')}
        </Button>
        <Button
          variant="quiet"
          disabled={backupDir === '' || backupSaving}
          onclick={() => (backupDir = '')}
        >
          {t('settings.backupDirDefault')}
        </Button>
        {#if backupSaved}
          <span data-testid="settings-backup-saved"><Badge tone="success">
            {t('settings.saved')}
          </Badge></span>
        {/if}
      </div>

      {#if folder}
        <dl class="where" data-testid="settings-backup-where">
          <div>
            <dt>{t('settings.backupDirNow')}</dt>
            <dd class="path">{folder.directory}</dd>
          </div>
        </dl>
        {#if folder.synchronised_by}
          <p class="note" data-testid="settings-backup-synchronised">
            {t('settings.backupSynchronised', { name: folder.synchronised_by })}
          </p>
        {/if}
      {/if}
      <p class="note">{t('settings.backupMoved')} {t('settings.backupSchedule')}</p>
    </Panel>

    <Panel title={t('settings.mcpTitle')} description={t('settings.mcpNote')}>
      <dl class="where">
        <div>
          <dt>{t('settings.mcpAddress')}</dt>
          <dd class="path" data-testid="settings-mcp">{meta.mcp_endpoint}</dd>
        </div>
      </dl>
      <div class="actions">
        <Button variant="secondary" onclick={copyAddress}>
          {copied ? t('settings.mcpCopied') : t('settings.mcpCopy')}
        </Button>
      </div>
    </Panel>

    <Panel title={t('settings.aboutTitle')}>
      <dl class="where" data-testid="settings-about">
        <div>
          <dt>{t('settings.aboutVersion')}</dt>
          <dd class="path">{meta.version}</dd>
        </div>
        <div>
          <dt>{t('settings.aboutSchema')}</dt>
          <dd class="path">{meta.schema_version}</dd>
        </div>
        <div>
          <dt>{t('settings.aboutData')}</dt>
          <dd class="path">{meta.data_dir}</dd>
        </div>
        <div>
          <dt>{t('settings.aboutDocuments')}</dt>
          <dd class="path">{meta.documents_dir}</dd>
        </div>
      </dl>
    </Panel>
  {/if}
</div>

<style>
  .screen {
    display: flex;
    flex-direction: column;
    gap: var(--space-5);
  }

  .pair {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: var(--space-4);
  }

  .actions {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    margin-top: var(--space-4);
  }

  .note {
    margin: var(--space-3) 0 0;
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .where {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2) var(--space-6);
    margin: var(--space-4) 0 0;
  }

  .where div {
    display: flex;
    align-items: baseline;
    gap: var(--space-2);
  }

  .where dt {
    color: var(--text-muted);
    font-size: var(--text-sm);
    /* The label stays whole and the path wraps instead: at 768 in Polish, "Kopie są zapisywane
       do" broke after "zapisywane" and left "do" alone on the next line beside the path. */
    white-space: nowrap;
  }

  .where dd {
    margin: 0;
  }

  .path {
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    font-variant-numeric: tabular-nums;
    overflow-wrap: anywhere;
  }
</style>
