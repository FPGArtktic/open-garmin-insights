<script lang="ts">
  import type { Snippet } from 'svelte'

  import { t } from '../i18n/index.svelte'
  import Button from './Button.svelte'

  /**
   * A modal that names a consequence before it happens.
   *
   * A native `<dialog>` opened with `showModal()`, because the browser then does the parts that
   * are easy to get wrong: focus goes inside and stays there, Escape closes it, and everything
   * behind it is inert. A hand-rolled overlay would have to reimplement all three and would be
   * worse at each.
   */
  let {
    open = $bindable(false),
    title,
    confirmLabel,
    confirmVariant = 'danger',
    busy = false,
    confirmDisabled = false,
    onconfirm,
    children,
    testid = '',
    printable = false,
  }: {
    open?: boolean
    title: string
    confirmLabel: string
    confirmVariant?: 'primary' | 'secondary' | 'quiet' | 'danger'
    /** Something is in flight. Locks *both* buttons, because neither should start a second one. */
    busy?: boolean
    /**
     * The confirm button alone is not available yet -- a form in the dialog is incomplete.
     *
     * Separate from `busy` on purpose. Passing "not ready" as `busy` also disabled **Cancel**,
     * so a dialog asking for a password could only be left with Escape until a valid one had
     * been typed into it. A way out is not a thing to earn.
     */
    confirmDisabled?: boolean
    onconfirm: () => void
    children: Snippet
    /**
     * Needed once a screen carries more than one of these. The Data screen carries three, and a
     * bare `dialog` selector then matches all of them whether they are open or not.
     */
    testid?: string
    /**
     * This dialog's contents are what a print should contain, and the rest of the page is not.
     * The `@media print` rules in `tokens.css` key off the class this adds.
     */
    printable?: boolean
  } = $props()

  let element = $state<HTMLDialogElement | null>(null)
  const headingId = `dialog-${Math.random().toString(36).slice(2, 9)}`

  $effect(() => {
    const dialog = element
    if (!dialog) return
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  })
</script>

<dialog
  bind:this={element}
  class:printable
  aria-labelledby={headingId}
  data-testid={testid || undefined}
  onclose={() => (open = false)}
  oncancel={() => (open = false)}
>
  <h2 id={headingId}>{title}</h2>
  <div class="body">
    {@render children()}
  </div>
  <footer>
    <Button variant="quiet" disabled={busy} onclick={() => (open = false)}>
      {t('common.cancel')}
    </Button>
    <Button
      variant={confirmVariant}
      disabled={busy || confirmDisabled}
      onclick={onconfirm}
      data-testid={testid ? `${testid}-confirm` : 'confirm'}
    >
      {confirmLabel}
    </Button>
  </footer>
</dialog>

<style>
  dialog {
    width: min(var(--dialog-max), calc(100vw - var(--space-8)));
    padding: var(--space-6);
    border: var(--border-width) solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--bg-raised);
    color: var(--text);
  }

  dialog::backdrop {
    background: var(--backdrop);
  }

  h2 {
    margin: 0 0 var(--space-4);
    font-size: var(--text-lg);
    font-weight: var(--weight-strong);
  }

  .body {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
    font-size: var(--text-sm);
    line-height: var(--leading-normal);
  }

  footer {
    display: flex;
    justify-content: flex-end;
    gap: var(--space-2);
    margin-top: var(--space-6);
  }
</style>
