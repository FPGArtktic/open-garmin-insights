<script lang="ts">
  /**
   * What the application is set to, as opposed to what it holds.
   *
   * Only what something reads. A screen full of switches that do nothing is worse than a short
   * screen: it reads as a promise. So the backfill window and `backup_encrypt_local` -- a field
   * nothing in the application looks at -- are not here, and the schedule stays on the Data
   * screen beside the backups it writes. The Claude panel appears only once Claude is the chosen
   * backend, and never in offline mode, where Claude is not asked at all.
   *
   * Two kinds of control, and they behave differently on purpose. A select or a switch is a
   * finished choice the moment it moves, so it saves itself. A typed path or a number is not
   * finished until the user says so, and can be wrong in ways the server has to judge, so it
   * waits for a button and can come back with a reason.
   */
  import {
    ApiError,
    discoverModels,
    forgetClaudeKey,
    getAssistantPrompt,
    getClaudeKey,
    getMeta,
    listBackups,
    listClaudeModels,
    getSettings,
    saveSettings,
    setClaudeKey,
    testAssistant,
    type AssistantTest,
    type BackupFolder,
    type ClaudeKeyState,
    type ClaudeModel,
    type DiscoveredModel,
    type Meta,
    type Settings,
  } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import MealSlotsPanel from './MealSlotsPanel.svelte'
  import RoutePrivacyPanel from './RoutePrivacyPanel.svelte'
  import TargetsPanel from './TargetsPanel.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import TextArea from '../lib/components/TextArea.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import Toggle from '../lib/components/Toggle.svelte'
  import { formatNumber, getLanguage, LANGUAGES, t, type Language } from '../lib/i18n/index.svelte'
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

  // The assistant's own panel. Which backend it uses is a select, so it saves itself; the
  // instructions are typed, so they wait for a button.
  let extra = $state('')
  let extraSaving = $state(false)
  let extraSaved = $state(false)
  let extraError = $state('')
  let prompt = $state<{ version: string; text: string } | null>(null)
  let promptError = $state('')
  let testing = $state(false)
  let tested = $state<AssistantTest | null>(null)
  let testError = $state('')

  // Claude. The key goes into the system keyring and never comes back out: the screen only ever
  // learns whether one is stored. It is asked only while the Claude panel is showing, because
  // reading a keyring can put an unlock prompt in front of the person.
  let claudeKey = $state('')
  let keyState = $state<ClaudeKeyState | null>(null)
  let keyError = $state('')
  let keySaving = $state(false)
  let claudeModels = $state<ClaudeModel[]>([])
  let claudeAsked = $state(false)
  let claudeAsking = $state(false)
  let claudeModelError = $state('')
  let claudeModelName = $state('')
  let claudeModelSaving = $state(false)
  let claudeModelSaved = $state(false)

  /**
   * The backends on offer. Claude is hidden in offline mode rather than offered and refused; if
   * it was chosen before offline mode was switched on, it stays in the list so the select still
   * shows what is stored, and a sentence beside it says it is not asked.
   */
  const backends = $derived(
    settings === null
      ? []
      : ['none', 'openai_compatible'].concat(
          settings.offline && settings.llm_backend !== 'claude' ? [] : ['claude'],
        ),
  )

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
      extra = readSettings.llm_extra_instructions
      claudeModelName = readSettings.claude_model
      failure = ''
      if (readSettings.llm_backend === 'claude' && !readSettings.offline) void refreshKey()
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
   * Save the address and the identifier as one pair.
   *
   * Both are typed, and both can be wrong in ways only the server can judge, so by this screen's
   * own rule they wait for a button rather than saving themselves. That is also the only way the
   * address can be saved at all when the runtime will not answer: asking saves it, but asking is
   * exactly what fails, and a `change` on the identifier does not fire when the identifier has
   * not changed. Without a button, someone who moved their runtime to another port could not
   * record the new address.
   *
   * `llm_backend` follows only from `none` and back to it. Choosing a local model while nothing
   * is chosen makes it the assistant's backend, because someone who picked a model and was told
   * it was saved expects it to be used; clearing it while it is the backend turns the assistant
   * off, because an endpoint without a model is not a backend. **A chosen Claude is left alone**:
   * this panel used to write the backend unconditionally, so tidying the local model would have
   * silently switched someone who uses Claude back to a local endpoint.
   */
  async function saveModel() {
    const address = endpoint.trim()
    const name = modelName.trim()
    const was = settings
    modelSaving = true
    modelSaved = false
    modelError = ''
    const update: Partial<Settings> = { llm_base_url: address, llm_model: name }
    if (address && name && settings?.llm_backend === 'none') update.llm_backend = 'openai_compatible'
    if (!(address && name) && settings?.llm_backend === 'openai_compatible') {
      update.llm_backend = 'none'
    }
    try {
      settings = await saveSettings(update)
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

  async function setBackend(value: string) {
    const was = settings
    try {
      settings = await saveSettings({ llm_backend: value })
      if (value === 'claude' && !settings.offline) void refreshKey()
    } catch {
      settings = was
    }
  }

  /**
   * One trivial question to the chosen model, timed. A local model that is still loading answers
   * slowly the first time, and this is where the person finds that out rather than on the
   * Assistant screen.
   */
  async function testConnection() {
    testing = true
    tested = null
    testError = ''
    try {
      tested = await testAssistant()
    } catch (error) {
      testError = error instanceof ApiError ? error.code : 'unexpected_error'
    } finally {
      testing = false
    }
  }

  async function saveExtra() {
    extraSaving = true
    extraSaved = false
    extraError = ''
    try {
      settings = await saveSettings({ llm_extra_instructions: extra })
      extraSaved = true
      // A prompt on screen would now show the old instructions.
      prompt = null
    } catch (error) {
      extraError = error instanceof ApiError ? error.code : 'unexpected_error'
    } finally {
      extraSaving = false
    }
  }

  /** The prompt exactly as it would be sent now, in the language and units on screen. */
  async function togglePrompt() {
    if (prompt) {
      prompt = null
      return
    }
    promptError = ''
    try {
      prompt = await getAssistantPrompt(getLanguage(), getUnits())
    } catch (error) {
      promptError = error instanceof ApiError ? error.code : 'unexpected_error'
    }
  }

  async function refreshKey() {
    keyError = ''
    try {
      keyState = await getClaudeKey()
    } catch (error) {
      keyState = null
      keyError = error instanceof ApiError ? error.code : 'unexpected_error'
    }
  }

  async function storeKey() {
    keySaving = true
    keyError = ''
    try {
      keyState = await setClaudeKey(claudeKey.trim())
      // Out of the page as soon as it is in the keyring.
      claudeKey = ''
    } catch (error) {
      keyError = error instanceof ApiError ? error.code : 'unexpected_error'
    } finally {
      keySaving = false
    }
  }

  async function removeKey() {
    keySaving = true
    keyError = ''
    try {
      keyState = await forgetClaudeKey()
      claudeModels = []
      claudeAsked = false
    } catch (error) {
      keyError = error instanceof ApiError ? error.code : 'unexpected_error'
    } finally {
      keySaving = false
    }
  }

  async function askClaude() {
    claudeAsking = true
    claudeModelError = ''
    claudeModelSaved = false
    try {
      claudeModels = (await listClaudeModels()).models
      claudeAsked = true
    } catch (error) {
      claudeModels = []
      claudeAsked = false
      claudeModelError = error instanceof ApiError ? error.code : 'unexpected_error'
    } finally {
      claudeAsking = false
    }
  }

  async function saveClaudeModel() {
    const was = settings
    claudeModelSaving = true
    claudeModelSaved = false
    claudeModelError = ''
    try {
      settings = await saveSettings({ claude_model: claudeModelName.trim() })
      claudeModelSaved = true
    } catch (error) {
      settings = was
      claudeModelError = error instanceof ApiError ? error.code : 'unexpected_error'
    } finally {
      claudeModelSaving = false
    }
  }

  async function chooseClaudeModel(id: string) {
    claudeModelName = id
    await saveClaudeModel()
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

    <RoutePrivacyPanel />

    <MealSlotsPanel />

    <TargetsPanel />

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

    <Panel
      title={t('settings.assistantTitle')}
      description={t('settings.assistantNote')}
      testid="settings-assistant"
    >
      <div class="pair">
        <SelectField
          label={t('settings.assistantBackend')}
          hint={t('settings.assistantBackendHint')}
          value={settings.llm_backend}
          testid="settings-assistant-backend"
          options={backends.map((backend) => ({
            value: backend,
            label: t(`settings.backend.${backend}`),
          }))}
          onchange={setBackend}
        />
      </div>
      {#if settings.offline && settings.llm_backend === 'claude'}
        <p class="note" data-testid="settings-claude-offline">
          {t('error.assistant_claude_offline')}
        </p>
      {/if}
      <div class="actions">
        <Button
          variant="secondary"
          disabled={testing || settings.llm_backend === 'none'}
          onclick={testConnection}
          data-testid="settings-assistant-test"
        >
          {testing ? t('settings.assistantTesting') : t('settings.assistantTest')}
        </Button>
      </div>
      {#if tested}
        <p class="note" data-testid="settings-assistant-tested">
          <!-- Below a second in milliseconds: "0.0 s" reads as "did not answer". -->
          {tested.elapsed_ms < 1000
            ? t('settings.assistantTestedMs', {
                model: tested.model,
                ms: formatNumber(tested.elapsed_ms),
              })
            : t('settings.assistantTested', {
                model: tested.model,
                seconds: formatNumber(tested.elapsed_ms / 1000, 1),
              })}
          {#if tested.reply}<span class="given">“{tested.reply}”</span>{/if}
        </p>
      {:else if testError}
        <p class="note" data-testid="settings-assistant-test-error">{t(`error.${testError}`)}</p>
      {/if}

      <div class="named">
        <TextArea
          label={t('settings.assistantExtra')}
          hint={t('settings.assistantExtraHint')}
          bind:value={extra}
          maxlength={2000}
          rows={3}
          testid="settings-assistant-extra"
          error={extraError ? t(`error.${extraError}`) : ''}
        />
      </div>
      <div class="actions">
        <Button
          variant="primary"
          disabled={extra === settings.llm_extra_instructions || extraSaving}
          onclick={saveExtra}
          data-testid="settings-assistant-extra-save"
        >
          {t('settings.save')}
        </Button>
        <Button variant="secondary" onclick={togglePrompt} data-testid="settings-assistant-prompt">
          {prompt ? t('settings.assistantPromptHide') : t('settings.assistantPromptShow')}
        </Button>
        {#if extraSaved}
          <span data-testid="settings-assistant-extra-saved"><Badge tone="success">
            {t('settings.saved')}
          </Badge></span>
        {/if}
      </div>
      {#if promptError}
        <p class="note">{t(`error.${promptError}`)}</p>
      {/if}
      {#if prompt}
        <p class="note">{t('settings.assistantPromptNote', { version: prompt.version })}</p>
        <pre class="prompt" data-testid="settings-assistant-prompt-text">{prompt.text}</pre>
      {/if}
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

    {#if settings.llm_backend === 'claude' && !settings.offline}
      <Panel title={t('settings.claudeTitle')} description={t('settings.claudeNote')}
        testid="settings-claude">
        {#if keyState && keyState.state !== 'ready'}
          <p class="note">{t(`error.keyring_${keyState.state}`)}</p>
        {:else if keyState?.stored}
          <p class="note" data-testid="settings-claude-key-stored">{t('settings.claudeKeyStored')}</p>
        {:else if keyState}
          <p class="note" data-testid="settings-claude-key-none">{t('settings.claudeKeyNone')}</p>
        {/if}

        <div class="named">
          <TextField
            label={t('settings.claudeKey')}
            hint={t('settings.claudeKeyHint')}
            type="password"
            autocomplete="off"
            bind:value={claudeKey}
            testid="settings-claude-key"
            error={keyError ? t(`error.${keyError}`) : ''}
          />
        </div>
        <div class="actions">
          <Button
            variant="primary"
            disabled={!claudeKey.trim() || keySaving}
            onclick={storeKey}
            data-testid="settings-claude-key-save"
          >
            {t('settings.claudeKeySave')}
          </Button>
          {#if keyState?.stored}
            <Button
              variant="quiet"
              disabled={keySaving}
              onclick={removeKey}
              data-testid="settings-claude-key-remove"
            >
              {t('settings.claudeKeyRemove')}
            </Button>
          {/if}
        </div>

        <div class="actions">
          <Button
            variant="secondary"
            disabled={claudeAsking || !keyState?.stored}
            onclick={askClaude}
            data-testid="settings-claude-ask"
          >
            {claudeAsking ? t('settings.modelAsking') : t('settings.claudeAsk')}
          </Button>
        </div>
        {#if claudeAsked && claudeModels.length}
          <ul class="models" data-testid="settings-claude-models">
            {#each claudeModels as model (model.id)}
              <li>
                <label>
                  <input
                    type="radio"
                    name="claude-model"
                    value={model.id}
                    checked={settings.claude_model === model.id}
                    onchange={() => chooseClaudeModel(model.id)}
                  />
                  <span class="identifier">{model.id}</span>
                  {#if model.name}<span class="given">{model.name}</span>{/if}
                </label>
              </li>
            {/each}
          </ul>
        {/if}

        <div class="named">
          <TextField
            label={t('settings.modelChoose')}
            hint={t('settings.claudeModelHint')}
            bind:value={claudeModelName}
            testid="settings-claude-model"
            error={claudeModelError ? t(`error.${claudeModelError}`) : ''}
          />
        </div>
        <div class="actions">
          <Button
            variant="primary"
            disabled={claudeModelName.trim() === settings.claude_model || claudeModelSaving}
            onclick={saveClaudeModel}
            data-testid="settings-claude-model-save"
          >
            {t('settings.save')}
          </Button>
          {#if claudeModelSaved}
            <span data-testid="settings-claude-model-saved"><Badge tone="success">
              {t('settings.saved')}
            </Badge></span>
          {/if}
        </div>
        {#if !settings.claude_model}
          <p class="note" data-testid="settings-claude-model-none">{t('settings.modelNone')}</p>
        {/if}
      </Panel>
    {/if}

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

  .prompt {
    margin: var(--space-3) 0 0;
    padding: var(--space-3);
    max-height: 360px;
    overflow: auto;
    border: var(--border-width) solid var(--border);
    border-radius: var(--radius);
    background: var(--bg-sunken);
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    white-space: pre-wrap;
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
