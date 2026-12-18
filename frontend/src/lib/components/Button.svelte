<script lang="ts">
  import type { Snippet } from 'svelte'

  /** The only button in the application. Four intents, one height, one radius. */
  let {
    variant = 'secondary',
    type = 'button',
    disabled = false,
    fullWidth = false,
    onclick,
    children,
    ...rest
  }: {
    variant?: 'primary' | 'secondary' | 'quiet' | 'danger'
    type?: 'button' | 'submit'
    disabled?: boolean
    fullWidth?: boolean
    onclick?: (event: MouseEvent) => void
    children: Snippet
    [key: string]: unknown
  } = $props()
</script>

<button
  class="button {variant}"
  class:full={fullWidth}
  {type}
  {disabled}
  {onclick}
  {...rest}
>
  {@render children()}
</button>

<style>
  .button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: var(--space-2);
    min-height: 32px;
    padding: 0 var(--space-3);
    border: var(--border-width) solid transparent;
    border-radius: var(--radius);
    background: transparent;
    color: var(--text);
    font-family: inherit;
    font-size: var(--text-base);
    font-weight: var(--weight-strong);
    line-height: 1;
    cursor: pointer;
    transition: background-color var(--duration) var(--easing),
      border-color var(--duration) var(--easing);
  }

  .button.full {
    width: 100%;
  }

  .button:disabled {
    cursor: not-allowed;
    opacity: 0.45;
  }

  .primary {
    background: var(--accent);
    border-color: var(--accent);
    color: var(--accent-text);
  }

  .primary:hover:not(:disabled) {
    background: var(--accent-hover);
    border-color: var(--accent-hover);
  }

  .primary:active:not(:disabled) {
    background: var(--accent-active);
  }

  .secondary {
    background: var(--bg-raised);
    border-color: var(--border-strong);
  }

  .secondary:hover:not(:disabled) {
    background: var(--bg-hover);
  }

  .quiet:hover:not(:disabled) {
    background: var(--bg-hover);
  }

  .danger {
    border-color: var(--border-strong);
    color: var(--danger);
  }

  .danger:hover:not(:disabled) {
    background: var(--danger-subtle);
    border-color: var(--danger);
  }
</style>
