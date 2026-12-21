<script lang="ts">
  /**
   * Metric or imperial. Beside the language and theme controls, because like them it changes how
   * the same data is shown and nothing about the data itself.
   */
  import { t } from '../i18n/index.svelte'
  import { chooseUnits } from '../preferences'
  import { getUnits, UNIT_SYSTEMS, type UnitSystem } from '../units.svelte'

  const id = 'unit-select'
</script>

<div class="units">
  <label class="visually-hidden" for={id}>{t('unitSystem.label')}</label>
  <select
    {id}
    value={getUnits()}
    onchange={(event) => chooseUnits(event.currentTarget.value as UnitSystem)}
  >
    {#each UNIT_SYSTEMS as system (system)}
      <option value={system}>{t(`unitSystem.${system}`)}</option>
    {/each}
  </select>
</div>

<style>
  select {
    appearance: none;
    padding: 0 var(--space-6) 0 var(--space-2);
    height: 2rem;
    border: var(--border-width) solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--bg-raised);
    color: var(--text);
    font: inherit;
    font-size: var(--text-sm);
    cursor: pointer;
    background-image: linear-gradient(45deg, transparent 50%, currentColor 50%),
      linear-gradient(135deg, currentColor 50%, transparent 50%);
    background-position:
      right 0.95rem center,
      right 0.6rem center;
    background-size:
      5px 5px,
      5px 5px;
    background-repeat: no-repeat;
  }

  select:hover {
    background-color: var(--bg-hover);
  }

  select:focus-visible {
    outline: var(--focus-width) solid var(--focus-ring);
    outline-offset: 2px;
  }
</style>
