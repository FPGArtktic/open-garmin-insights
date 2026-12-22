<script lang="ts">
  /**
   * A labelled field for more than one line: a question to the assistant, instructions for it.
   *
   * The same shape as `TextField` -- label, hint, error described by id so it is announced -- so
   * the two read as one family. `onsubmit` is Ctrl+Enter (or Cmd+Enter), because Enter alone has
   * to stay a new line in a field whose point is that it can hold several.
   */
  let {
    value = $bindable(''),
    label,
    hint = '',
    error = '',
    rows = 3,
    maxlength = undefined,
    disabled = false,
    testid = '',
    onsubmit = undefined,
  }: {
    value?: string
    label: string
    hint?: string
    error?: string
    rows?: number
    maxlength?: number
    disabled?: boolean
    testid?: string
    onsubmit?: () => void
  } = $props()

  const id = `area-${Math.random().toString(36).slice(2, 9)}`
  const describedBy = $derived(error ? `${id}-error` : hint ? `${id}-hint` : undefined)

  function keydown(event: KeyboardEvent) {
    if (onsubmit && event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault()
      onsubmit()
    }
  }
</script>

<div class="field">
  <label for={id}>{label}</label>
  <textarea
    {id}
    {rows}
    {maxlength}
    {disabled}
    class:invalid={!!error}
    data-testid={testid || undefined}
    bind:value
    onkeydown={keydown}
    aria-invalid={error ? 'true' : undefined}
    aria-describedby={describedBy}
  ></textarea>
  {#if error}
    <p class="error" id={`${id}-error`} data-testid={testid ? `${testid}-error` : undefined}>
      {error}
    </p>
  {:else if hint}
    <p class="hint" id={`${id}-hint`}>{hint}</p>
  {/if}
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

  textarea {
    padding: var(--space-2) var(--space-3);
    border: var(--border-width) solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--bg-raised);
    color: var(--text);
    font-family: inherit;
    font-size: var(--text-base);
    line-height: var(--leading-normal);
    resize: vertical;
  }

  textarea:focus {
    outline: none;
    border-color: var(--accent);
  }

  textarea.invalid {
    border-color: var(--danger);
  }

  textarea:disabled {
    cursor: not-allowed;
    opacity: 0.6;
  }

  .hint,
  .error {
    margin: 0;
    font-size: var(--text-sm);
  }

  .hint {
    color: var(--text-muted);
  }

  .error {
    color: var(--danger);
  }
</style>
