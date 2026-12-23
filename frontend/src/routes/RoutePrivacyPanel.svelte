<script lang="ts">
  /**
   * How much of every route is hidden around its start and its finish.
   *
   * A route starts and ends at home far more often than not, so the default hides 300 m around
   * both ends and turning it off is never one click: the dialog says what "off" means before it
   * is saved. Choosing any distance other than off is saved at once, because it only ever hides
   * more or less of the same track and never shows the front door.
   */
  import { getSettings, saveSettings, type Settings } from '../lib/api'
  import ConfirmDialog from '../lib/components/ConfirmDialog.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import { t } from '../lib/i18n/index.svelte'
  import { formatDistance } from '../lib/units.svelte'

  const CHOICES = [100, 200, 300, 500, 1000]

  let settings = $state<Settings | null>(null)
  let asking = $state(false)
  let saving = $state(false)
  let failure = $state('')
  /**
   * What the select shows. Held apart from the stored value because choosing "off" opens the
   * dialog first: cancelled, the select has to go back to what is stored, and a native select
   * keeps whatever was picked unless it is told otherwise.
   */
  let chosen = $state('300')

  $effect(() => {
    if (!asking && settings) chosen = String(settings.privacy_radius_m)
  })

  $effect(() => {
    void getSettings().then(
      (loaded) => (settings = loaded),
      () => (failure = 'unexpected_error'),
    )
  })

  /** The usual choices, plus whatever is stored if it is none of them, so it is never hidden. */
  const options = $derived.by(() => {
    const stored = settings?.privacy_radius_m ?? 300
    const metres = [...new Set([...CHOICES, ...(stored > 0 ? [stored] : [])])].sort((a, b) => a - b)
    return [
      ...metres.map((value) => {
        const shown = formatDistance(value)
        return { value: String(value), label: `${shown.value} ${shown.unit}` }
      }),
      { value: '0', label: t('settings.privacyOff') },
    ]
  })

  async function save(metres: number) {
    const was = settings
    saving = true
    failure = ''
    try {
      settings = await saveSettings({ privacy_radius_m: metres })
    } catch {
      settings = was
      chosen = String(was?.privacy_radius_m ?? 300)
      failure = 'unexpected_error'
    } finally {
      saving = false
    }
  }

  function choose(value: string) {
    const metres = Number(value)
    if (metres === 0) {
      asking = true
      return
    }
    void save(metres)
  }
</script>

{#if settings}
  <Panel title={t('settings.privacyTitle')} description={t('settings.privacyNote')}>
    <div class="pair">
      <SelectField
        label={t('settings.privacyRadius')}
        hint={t('settings.privacyRadiusHint')}
        bind:value={chosen}
        testid="settings-privacy-radius"
        {options}
        onchange={choose}
      />
    </div>
    {#if settings.privacy_radius_m === 0}
      <p class="warning" data-testid="settings-privacy-off">{t('settings.privacyIsOff')}</p>
    {/if}
    {#if failure}
      <p class="warning" role="alert">{t(`error.${failure}`)}</p>
    {/if}
  </Panel>

  <ConfirmDialog
    bind:open={asking}
    title={t('settings.privacyOffTitle')}
    confirmLabel={t('settings.privacyOffConfirm')}
    busy={saving}
    onconfirm={async () => {
      await save(0)
      asking = false
    }}
    testid="settings-privacy-dialog"
  >
    <p><strong>{t('settings.privacyOffConsequence')}</strong></p>
    <p>{t('settings.privacyOffWhere')}</p>
    <p>{t('settings.privacyOffUndo')}</p>
  </ConfirmDialog>
{/if}

<style>
  .pair {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
    gap: var(--space-4);
  }

  .warning {
    margin: var(--space-3) 0 0;
    max-width: 72ch;
  }
</style>
