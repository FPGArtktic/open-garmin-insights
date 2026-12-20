<script lang="ts">
  /** A labelled native select. Native on purpose: it is keyboard-correct on every platform. */
  let {
    value = $bindable(''),
    label,
    options,
    disabled = false,
    hint = '',
    testid = '',
  }: {
    value?: string
    label: string
    options: { value: string; label: string }[]
    disabled?: boolean
    hint?: string
    /** Names this control for a test. Position is not a name: inserting a field renumbers it. */
    testid?: string
  } = $props()

  const id = `select-${Math.random().toString(36).slice(2, 9)}`
</script>

<div class="field">
  <label for={id}>{label}</label>
  <select {id} {disabled} bind:value data-testid={testid || undefined}>
    {#each options as option (option.value)}
      <option value={option.value}>{option.label}</option>
    {/each}
  </select>
  {#if hint}<p class="hint">{hint}</p>{/if}
</div>

<style>
  .field {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }

  label {
    font-size: var(--text-sm);
    font-weight: var(--weight-strong);
  }

  select {
    min-height: 32px;
    padding: 0 var(--space-2);
    border: var(--border-width) solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--bg-raised);
    color: var(--text);
    font-family: inherit;
    font-size: var(--text-base);
    cursor: pointer;
  }

  select:disabled {
    cursor: not-allowed;
    opacity: 0.6;
  }

  .hint {
    color: var(--text-muted);
    font-size: var(--text-xs);
  }
</style>
