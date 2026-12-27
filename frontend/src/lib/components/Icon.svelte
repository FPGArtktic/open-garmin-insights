<script lang="ts">
  /**
   * The one icon set. Outline, 24x24, 1.5 stroke, drawn from simple geometry so every icon is
   * consistent and nothing depends on a font or an external file.
   *
   * Decorative by default: an icon next to a text label is hidden from assistive technology.
   * Pass `label` when the icon is the only thing a control shows.
   */
  import type { IconName } from './icon-names'

  let {
    name,
    label = '',
    size = 18,
  }: { name: IconName; label?: string; size?: number } = $props()
</script>

<svg
  class="icon"
  width={size}
  height={size}
  viewBox="0 0 24 24"
  fill="none"
  stroke="currentColor"
  stroke-width="1.5"
  stroke-linecap="round"
  stroke-linejoin="round"
  aria-hidden={label ? undefined : 'true'}
  role={label ? 'img' : undefined}
  aria-label={label || undefined}
>
  {#if name === 'overview'}
    <rect x="3" y="3" width="7" height="8" /><rect x="14" y="3" width="7" height="5" />
    <rect x="14" y="11" width="7" height="10" /><rect x="3" y="14" width="7" height="7" />
  {:else if name === 'activities'}
    <polyline points="3 17 8 12 12 15 21 6" /><polyline points="15 6 21 6 21 12" />
  {:else if name === 'recovery'}
    <polyline points="3 12 7 12 9 7 13 17 15 12 21 12" />
  {:else if name === 'nutrition'}
    <path d="M4 11h16a8 8 0 0 1-16 0Z" /><line x1="3" y1="20" x2="21" y2="20" />
    <line x1="12" y1="4" x2="12" y2="8" />
  {:else if name === 'fasting'}
    <!-- An hourglass: time passing, and nothing about food or the body. -->
    <line x1="6" y1="3" x2="18" y2="3" /><line x1="6" y1="21" x2="18" y2="21" />
    <path d="M8 3v3l4 6-4 6v3" /><path d="M16 3v3l-4 6 4 6v3" />
  {:else if name === 'weight'}
    <rect x="3" y="7" width="18" height="14" rx="2" /><polyline points="8 13 12 11 16 13" />
    <line x1="12" y1="3" x2="12" y2="7" />
  {:else if name === 'charts'}
    <line x1="4" y1="20" x2="20" y2="20" /><rect x="6" y="11" width="3" height="7" />
    <rect x="11" y="6" width="3" height="12" /><rect x="16" y="14" width="3" height="4" />
  {:else if name === 'assistant'}
    <path d="M4 5h16v11H9l-5 4Z" /><line x1="8" y1="10" x2="16" y2="10" />
  {:else if name === 'data'}
    <ellipse cx="12" cy="6" rx="8" ry="3" /><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6" />
    <path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3" />
  {:else if name === 'settings'}
    <line x1="4" y1="7" x2="20" y2="7" /><line x1="4" y1="12" x2="20" y2="12" />
    <line x1="4" y1="17" x2="20" y2="17" /><circle cx="9" cy="7" r="2" />
    <circle cx="15" cy="12" r="2" /><circle cx="8" cy="17" r="2" />
  {:else if name === 'components'}
    <rect x="3" y="3" width="8" height="8" rx="1" /><rect x="13" y="3" width="8" height="8" rx="1" />
    <rect x="3" y="13" width="8" height="8" rx="1" /><rect x="13" y="13" width="8" height="8" rx="1" />
  {:else if name === 'sun'}
    <circle cx="12" cy="12" r="4" /><line x1="12" y1="2" x2="12" y2="5" />
    <line x1="12" y1="19" x2="12" y2="22" /><line x1="2" y1="12" x2="5" y2="12" />
    <line x1="19" y1="12" x2="22" y2="12" /><line x1="5" y1="5" x2="7" y2="7" />
    <line x1="17" y1="17" x2="19" y2="19" /><line x1="19" y1="5" x2="17" y2="7" />
    <line x1="7" y1="17" x2="5" y2="19" />
  {:else if name === 'moon'}
    <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z" />
  {:else if name === 'check'}
    <polyline points="4 12 9 17 20 6" />
  {:else if name === 'close'}
    <line x1="6" y1="6" x2="18" y2="18" /><line x1="18" y1="6" x2="6" y2="18" />
  {:else if name === 'alert'}
    <path d="M12 4 2.5 20h19Z" /><line x1="12" y1="10" x2="12" y2="14" />
    <line x1="12" y1="17" x2="12" y2="17.01" />
  {:else if name === 'info'}
    <circle cx="12" cy="12" r="9" /><line x1="12" y1="11" x2="12" y2="16" />
    <line x1="12" y1="8" x2="12" y2="8.01" />
  {:else if name === 'chevron-left'}
    <polyline points="15 5 8 12 15 19" />
  {:else if name === 'chevron-right'}
    <polyline points="9 5 16 12 9 19" />
  {:else if name === 'chevron-up'}
    <polyline points="5 15 12 8 19 15" />
  {:else if name === 'chevron-down'}
    <polyline points="5 9 12 16 19 9" />
  {:else if name === 'plus'}
    <line x1="12" y1="5" x2="12" y2="19" /><line x1="5" y1="12" x2="19" y2="12" />
  {:else if name === 'minus'}
    <line x1="5" y1="12" x2="19" y2="12" />
  {:else if name === 'trash'}
    <polyline points="4 7 20 7" /><path d="M9 7V5h6v2" />
    <path d="M6 7l1 13h10l1-13" /><line x1="10" y1="11" x2="10" y2="17" />
    <line x1="14" y1="11" x2="14" y2="17" />
  {:else if name === 'search'}
    <circle cx="11" cy="11" r="6" /><line x1="15.5" y1="15.5" x2="20" y2="20" />
  {:else if name === 'upload'}
    <polyline points="8 8 12 4 16 8" /><line x1="12" y1="4" x2="12" y2="15" />
    <path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" />
  {:else if name === 'refresh'}
    <path d="M20 12a8 8 0 1 1-2.3-5.6" /><polyline points="20 4 20 9 15 9" />
  {:else if name === 'external'}
    <path d="M14 4h6v6" /><line x1="20" y1="4" x2="11" y2="13" />
    <path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" />
  {:else if name === 'help'}
    <circle cx="12" cy="12" r="9" /><path d="M9.5 9.5a2.5 2.5 0 1 1 3.4 2.33c-.55.22-.9.74-.9 1.33V14" />
    <line x1="12" y1="17" x2="12" y2="17.01" />
  {:else if name === 'power'}
    <path d="M7.05 6.5a7 7 0 1 0 9.9 0" /><line x1="12" y1="3" x2="12" y2="12" />
  {/if}
</svg>

<style>
  .icon {
    flex: none;
    display: block;
  }
</style>
