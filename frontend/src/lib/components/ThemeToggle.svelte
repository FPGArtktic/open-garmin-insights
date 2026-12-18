<script lang="ts">
  import { getTheme, toggleTheme } from '../theme.svelte'
  import { t } from '../i18n/index.svelte'
  import Icon from './Icon.svelte'

  const theme = $derived(getTheme())
</script>

<button
  class="toggle"
  type="button"
  onclick={toggleTheme}
  aria-label={t('theme.toggle')}
  title={t('theme.toggle')}
  data-testid="theme-toggle"
>
  <Icon name={theme === 'dark' ? 'sun' : 'moon'} size={16} />
</button>

<style>
  .toggle {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    border: var(--border-width) solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--bg-raised);
    color: var(--text);
    cursor: pointer;
  }

  .toggle:hover {
    background: var(--bg-hover);
  }
</style>
