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
    discoverModels,
    getMeta,
    listBackups,
    getSettings,
    saveSettings,
    type BackupFolder,
    type DiscoveredModel,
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

  // The endpoint field is typed and asked about before it is saved, because asking about the
  // stored address would answer about the old one. It is saved from two places: when it
  // answered, and alongside a model named by hand -- which is the case where it never answers.
  // The server judges it either way, so a stored address is never one `models_url` would refuse.
  let endpoint = $state('')
  let models = $state<DiscoveredModel[]>([])
  let asked = $state(false)
  //: The address the list came from. A radio writes the address in the field, so a list left
  //: standing after the field was retyped would pair one runtime's model with another's
  //: address -- silently, since the identifier is right there in front of the user.
  let askedAbout = $state('')
  let asking = $state(false)
  let modelError = $state('')

  // The identifier itself, typed. It is the fallback the whole panel rests on: an endpoint that
  // will not answer -- `bitnet.cpp`, something behind a proxy, a runtime that serves the chat
  // API and not `/v1/models` -- leaves the list empty, and without this there would be no way
  // to name a model at all. It is also the only thing that shows what is *saved*: the list is
  // gone the moment the screen is left, so a choice made yesterday would otherwise be invisible
  // while still being the identifier the assistant would use.
  let modelName = $state('')
  let modelSaving = $state(false)
  let modelSaved = $state(false)

  const dirty = $derived(
    settings !== null &&
      (backupDir !== settings.backup_dir || backupKeep !== String(settings.backup_keep)),
  )

  // The address and the identifier are one setting in two fields: an identifier means nothing
  // without the address it lives at. So they are dirty together and saved together.
  /** The list is only shown while it still describes what is in the field. */
  const listBelongs = $derived(asked && endpoint.trim() === askedAbout)

  const modelDirty = $derived(
    settings !== null &&
      (endpoint.trim() !== settings.llm_base_url || modelName.trim() !== settings.llm_model),
  )

  async function load() {
    try {
      const [readMeta, readSettings] = await Promise.all([getMeta(), getSettings()])
      meta = readMeta
      settings = readSettings
      backupDir = readSettings.backup_dir
      backupKeep = String(readSettings.backup_keep)
      endpoint = readSettings.llm_base_url
      modelName = readSettings.llm_model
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
    // What each field held when the request left. The answer is written back only into a field
    // that still holds it, because the two fields need opposite things and a single rule cannot
    // give both. The folder is stored as sent, so writing it back changes nothing -- but anything
    // typed while the save was in flight was being *reverted*, and the Save button then went dead
    // because the component believed nothing had changed. `010` in the count is the other half:
    // the file holds 10, so the answer has to reach an untouched field or it would read `010`
    // against a stored 10 and Save would stay live for ever. Comparing the text, not the trimmed
    // or parsed value, is what tells "nobody touched this" from "the server tidied it".
    const sentDir = backupDir
    const sentKeep = backupKeep
    backupSaving = true
    backupError = ''
    backupSaved = false
    try {
      settings = await saveSettings({ backup_dir: backupDir.trim(), backup_keep: keep })
      if (backupDir === sentDir) backupDir = settings.backup_dir
      if (backupKeep === sentKeep) backupKeep = String(settings.backup_keep)
      backupSaved = true
      await refreshFolder()
    } catch (error) {
      backupError = error instanceof ApiError ? error.code : 'unexpected_error'
    } finally {
      backupSaving = false
    }
  }

  /** The usual choices, plus whatever is stored if it is none of them, so it is never hidden. */
  const syncIntervals = $derived(
    [...new Set([1, 3, 6, 12, 24, settings?.sync_interval_hours ?? 6])].sort((a, b) => a - b),
  )

  async function setSyncInterval(value: string) {
    const was = settings
    try {
      settings = await saveSettings({ sync_interval_hours: Number(value) })
    } catch {
      settings = was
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

  /**
   * Ask the endpoint what it serves. **Nothing is saved by asking.**
   *
   * It saved the address at first, on the reasoning that a user who asked about it meant to use
   * it. That stored half a pair: the new runtime's address beside the old runtime's model, which
   * is a combination that works nowhere. A model belongs to the address it lives at, so the two
   * are written together or not at all -- by the button, or by a radio, which is a finished
   * choice of both.
   */
  async function askTheEndpoint() {
    // Read once, before the await, and use that for both the request and the label. Reading the
    // field again after the reply looked equivalent and was not: the field stays editable while
    // the request is in flight -- only the button is disabled -- so retyping the address during
    // a slow ask made `askedAbout` the NEW address while `models` held the OLD runtime's answer.
    // `listBelongs` then compared the new address with itself, found them equal, and presented
    // one runtime's models as living at another's address. Choosing one saved that pair, which
    // is the exact failure the label exists to prevent, and it was silent.
    const asking_about = endpoint.trim()
    asking = true
    modelError = ''
    modelSaved = false
    try {
      const answer = await discoverModels(asking_about)
      models = answer.models
      asked = true
      askedAbout = asking_about
    } catch (error) {
      models = []
      asked = false
      modelError = error instanceof ApiError ? error.code : 'unexpected_error'
    } finally {
      asking = false
    }
  }

  /**
   * Save an identifier, from a radio or from the field, and say which backend it belongs to.
   *
   * `llm_backend` is set here rather than left alone because this panel only ever talks to an
   * OpenAI-compatible endpoint -- that is what `/v1/models` is -- so a model chosen here is one.
   * Leaving it at `none` would mean the assistant, once it exists, reported no backend
   * configured to a user who had chosen a model and been told it was remembered.
   *
   * Clearing the field clears the backend with it: no model is not a backend either.
   */
  /**
   * Save the address and the identifier as one pair.
   *
   * Both are typed, and both can be wrong in ways only the server can judge, so by this screen's
   * own rule they wait for a button rather than saving themselves. That is also the only way the
   * address can be saved at all when the runtime will not answer: asking saves it, but asking is
   * exactly what fails, and a `change` on the identifier does not fire when the identifier has
   * not changed. Without a button, someone who moved their runtime to another port could not
   * record the new address.
   *
   * `llm_backend` needs **both** halves. A backend is an endpoint and a model, so one without
   * the other is not one, and saying it is would make the assistant report a backend it cannot
   * reach.
   */
  async function saveModel() {
    const address = endpoint.trim()
    const name = modelName.trim()
    const was = settings
    modelSaving = true
    modelSaved = false
    modelError = ''
    try {
      settings = await saveSettings({
        llm_base_url: address,
        llm_model: name,
        llm_backend: address && name ? 'openai_compatible' : 'none',
      })
      // The answer is deliberately *not* written back into the fields. The server stores these
      // two as typed, so the answer only ever repeats what was sent -- and writing it back
      // reverts anything typed while the save was in flight. Measured: clearing the address
      // immediately after saving left the old address in the field and the button disabled for
      // good. `modelDirty` trims, so a saved value still reads as saved.
      modelSaved = true
    } catch (error) {
      settings = was
      // Shown on the endpoint field: the address is the half the server judges.
      modelError = error instanceof ApiError ? error.code : 'unexpected_error'
    } finally {
      modelSaving = false
    }
  }

  /** A radio is a finished choice the moment it moves, so it fills the field and saves the pair. */
  async function chooseModel(id: string) {
    modelName = id
    await saveModel()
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
      <!-- Hidden in offline mode, where nothing syncs, rather than offered and ignored. -->
      {#if !settings.offline}
        <div class="pair sync">
          <SelectField
            label={t('settings.syncInterval')}
            hint={t('settings.syncIntervalHint')}
            value={String(settings.sync_interval_hours)}
            testid="settings-sync-interval"
            options={syncIntervals.map((hours) => ({
              value: String(hours),
              label: t('settings.syncEvery', { count: hours }),
            }))}
            onchange={setSyncInterval}
          />
        </div>
      {/if}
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
          type="numeric"
          bind:value={backupKeep}
          testid="settings-backup-keep"
          error={backupError === 'backup_keep' ? t('settings.backupKeepHint') : ''}
        />
      </div>

      <div class="actions">
        <Button
          variant="primary"
          disabled={!dirty || backupSaving}
          onclick={saveBackupFolder}
          data-testid="settings-backup-save"
        >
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

    <Panel title={t('settings.modelTitle')} description={t('settings.modelNote')}>
      <TextField
        label={t('settings.modelEndpoint')}
        hint={t('settings.modelEndpointHint')}
        bind:value={endpoint}
        testid="settings-model-endpoint"
        error={modelError ? t(`error.${modelError}`) : ''}
      />

      <div class="actions">
        <Button
          variant="secondary"
          disabled={asking}
          onclick={askTheEndpoint}
          data-testid="settings-model-ask"
        >
          {asking ? t('settings.modelAsking') : t('settings.modelAsk')}
        </Button>
      </div>

      {#if listBelongs}
        <p class="note" data-testid="settings-model-found">
          {t('settings.modelFound', { count: models.length })}
        </p>
      {/if}

      {#if listBelongs && models.length}
        <ul class="models" data-testid="settings-model-list">
          {#each models as model (model.id)}
            <li>
              <label>
                <input
                  type="radio"
                  name="llm-model"
                  value={model.id}
                  checked={settings.llm_model === model.id}
                  onchange={() => chooseModel(model.id)}
                />
                <span class="identifier">{model.id}</span>
                {#if model.name}<span class="given">{model.name}</span>{/if}
                <Badge tone="neutral">{t('settings.modelUnmeasured')}</Badge>
                {#if model.loaded === false}
                  <Badge tone="warning">{t('settings.modelUnloaded')}</Badge>
                {:else if model.loaded === true}
                  <Badge tone="info">{t('settings.modelLoaded')}</Badge>
                {/if}
              </label>
              {#if model.description}<p class="given">{model.description}</p>{/if}
            </li>
          {/each}
        </ul>
        <p class="note">{t('settings.modelUnmeasuredNote')}</p>
        {#if models.some((model) => model.loaded === false)}
          <p class="note" data-testid="settings-model-unloaded-note">
            {t('settings.modelUnloadedNote')}
          </p>
        {/if}
      {/if}

      <div class="named">
        <TextField
          label={t('settings.modelChoose')}
          hint={t('settings.modelChooseHint')}
          bind:value={modelName}
          testid="settings-model-name"
        />
      </div>

      <div class="actions">
        <Button
          variant="primary"
          disabled={!modelDirty || modelSaving}
          onclick={saveModel}
          data-testid="settings-model-save"
        >
          {t('settings.save')}
        </Button>
        {#if modelSaved}
          <span data-testid="settings-model-saved"><Badge tone="success">
            {t('settings.saved')}
          </Badge></span>
        {/if}
      </div>

      {#if !settings.llm_model}
        <p class="note" data-testid="settings-model-none">{t('settings.modelNone')}</p>
      {/if}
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

  .sync {
    margin-top: var(--space-4);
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

  .models {
    list-style: none;
    margin: var(--space-3) 0 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }

  .models label {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    flex-wrap: wrap;
    cursor: pointer;
  }

  .identifier {
    font-family: var(--font-mono);
    font-size: var(--text-sm);
  }

  /* The panel body has no gap of its own: every child brings its own top margin, and a field
     brings none because it is usually the first thing in a panel. This one is not. */
  .named {
    margin-top: var(--space-4);
  }

  .given {
    color: var(--text-muted);
    font-size: var(--text-sm);
    margin: 0;
  }

  /* The description sits under its own model, not under the list. Left where it fell it lines up
     with the radio button and reads as a stray sentence between two models. */
  .models li > .given {
    margin-left: var(--space-6);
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
