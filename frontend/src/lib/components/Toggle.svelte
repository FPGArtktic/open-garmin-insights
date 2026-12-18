<script lang="ts">
  /** A two-state switch. The label is always a real <label>, never a floating caption. */
  let {
    checked = $bindable(false),
    label,
    description = '',
    disabled = false,
    onchange,
  }: {
    checked?: boolean
    label: string
    description?: string
    disabled?: boolean
    onchange?: (value: boolean) => void
  } = $props()

  const id = `toggle-${Math.random().toString(36).slice(2, 9)}`

  function handle(event: Event) {
    checked = (event.currentTarget as HTMLInputElement).checked
    onchange?.(checked)
  }
</script>

<div class="row">
  <div class="text">
    <label for={id}>{label}</label>
    {#if description}<p class="description">{description}</p>{/if}
  </div>
  <input {id} type="checkbox" role="switch" {checked} {disabled} onchange={handle} />
</div>

<style>
  .row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-4);
    padding: var(--space-2) 0;
  }

  label {
    font-weight: var(--weight-strong);
  }

  .description {
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  input {
    appearance: none;
    flex: none;
    width: 36px;
    height: 20px;
    margin: 0;
    border: var(--border-width) solid var(--border-strong);
    border-radius: var(--radius-full);
    background: var(--bg-sunken);
    cursor: pointer;
    position: relative;
    transition: background-color var(--duration) var(--easing);
  }

  input::after {
    content: '';
    position: absolute;
    top: 2px;
    left: 2px;
    width: 14px;
    height: 14px;
    border-radius: var(--radius-full);
    background: var(--text-muted);
    transition: transform var(--duration) var(--easing);
  }

  input:checked {
    background: var(--accent);
    border-color: var(--accent);
  }

  input:checked::after {
    transform: translateX(16px);
    background: var(--accent-text);
  }

  input:disabled {
    cursor: not-allowed;
    opacity: 0.45;
  }
</style>
