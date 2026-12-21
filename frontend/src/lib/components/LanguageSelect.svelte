<script lang="ts">
  import { getLanguage, LANGUAGES, t, type Language } from '../i18n/index.svelte'
  import { chooseLanguage } from '../preferences'

  const current = $derived(getLanguage())

  function change(event: Event) {
    chooseLanguage((event.currentTarget as HTMLSelectElement).value as Language)
  }
</script>

<select
  class="language"
  value={current}
  onchange={change}
  aria-label={t('language.label')}
  data-testid="language-select"
>
  {#each LANGUAGES as code (code)}
    <option value={code}>{t(`language.${code}`)}</option>
  {/each}
</select>

<style>
  .language {
    height: 32px;
    padding: 0 var(--space-2);
    border: var(--border-width) solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--bg-raised);
    color: var(--text);
    font-family: inherit;
    font-size: var(--text-sm);
    cursor: pointer;
  }

  .language:hover {
    background: var(--bg-hover);
  }
</style>
