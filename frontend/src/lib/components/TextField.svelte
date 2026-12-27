<script lang="ts">
  /** A labelled text or number input. An error is described by id, so it is announced. */
  let {
    value = $bindable(''),
    label,
    type = 'text',
    placeholder = '',
    hint = '',
    error = '',
    disabled = false,
    suffix = '',
    testid = '',
    autocomplete = undefined,
  }: {
    value?: string
    label: string
    /**
     * `numeric` is a text input with a decimal keypad, and it exists instead of `number`.
     *
     * Two reasons, both measured. Svelte coerces `bind:value` on an `<input type="number">` to a
     * **number**, so a prop declared here as a string silently became one: on the diary that
     * turned `grams.replace(',', '.')` into a TypeError thrown out of a click handler, with no
     * console entry, no request and no message -- the button simply did nothing. And
     * `type="number"` rejects a decimal comma outright in most browsers, which is the separator
     * half this application's users write, so the value came back empty from a correctly typed
     * number. A text input keeps the string, takes a comma, and still offers a numeric keypad.
     *
     * `datetime-local` is the browser's own date-and-time picker, used by the fasting counter.
     * Its value is a string either way, `YYYY-MM-DDTHH:MM` in the computer's own zone.
     */
    type?: 'text' | 'numeric' | 'search' | 'password' | 'datetime-local'
    placeholder?: string
    hint?: string
    error?: string
    disabled?: boolean
    suffix?: string
    testid?: string
    /**
     * Passed through because a password field needs it: `new-password` stops a browser from
     * filling a stored site password into a field that is not one, and `current-password` is
     * what an existing backup's password is. Left undefined elsewhere.
     */
    autocomplete?: 'new-password' | 'current-password' | 'email' | 'one-time-code' | 'off'
  } = $props()

  const id = `field-${Math.random().toString(36).slice(2, 9)}`
  const describedBy = $derived(error ? `${id}-error` : hint ? `${id}-hint` : undefined)
</script>

<div class="field">
  <label for={id}>{label}</label>
  <div class="control" class:invalid={!!error}>
    <input
      {id}
      type={type === 'numeric' ? 'text' : type}
      inputmode={type === 'numeric' ? 'decimal' : undefined}
      {placeholder}
      {disabled}
      {autocomplete}
      data-testid={testid || undefined}
      bind:value
      aria-invalid={error ? 'true' : undefined}
      aria-describedby={describedBy}
    />
    {#if suffix}<span class="suffix">{suffix}</span>{/if}
  </div>
  {#if error}
    <!-- The message gets a hook of its own, derived from the field's. A test that reads the whole
         panel to find the reason also reads the hint, which is a sentence too, so it cannot tell
         "that is not a folder" from the hint that was there before anything went wrong. -->
    <p
      class="error"
      id={`${id}-error`}
      data-testid={testid ? `${testid}-error` : undefined}
    >{error}</p>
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

  .control {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    padding-right: var(--space-3);
    border: var(--border-width) solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--bg-raised);
  }

  .control:focus-within {
    border-color: var(--accent);
  }

  .control.invalid {
    border-color: var(--danger);
  }

  input {
    flex: 1;
    min-width: 0;
    min-height: 32px;
    padding: 0 var(--space-3);
    border: none;
    border-radius: var(--radius);
    background: transparent;
    color: var(--text);
    font-family: inherit;
    font-size: var(--text-base);
  }

  input[type='number'] {
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
  }

  input:focus {
    outline: none;
  }

  input:disabled {
    cursor: not-allowed;
    opacity: 0.6;
  }

  .suffix {
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .hint {
    color: var(--text-muted);
    font-size: var(--text-xs);
  }

  .error {
    color: var(--danger);
    font-size: var(--text-xs);
  }
</style>
