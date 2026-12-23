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

  /**
   * A printable dialog is moved to be a direct child of `<body>`, and this effect is declared
   * first so the move happens before anything opens it.
   *
   * It is here because of what printing needs rather than because of anything on screen.
   * `@media print` has to make everything except this dialog not exist -- `visibility: hidden`
   * was tried first and is not enough, because it keeps the hidden layout and the printer
   * paginates that: a reminder printed from the Data screen came out as one page of reminder
   * followed by two blank sheets, measured on a real PDF. `display: none` on the application's
   * root is what removes those pages, and that is only possible if the dialog is not inside it.
   *
   * A comment node holds the place it came from, so teardown puts it back and Svelte removes it
   * from the parent it knows about.
   */
  $effect(() => {
    const dialog = element
    if (!dialog || !printable) return
    const home = document.createComment('printable dialog')
    dialog.before(home)
    document.body.append(dialog)
    return () => home.replaceWith(dialog)
  })

  $effect(() => {
    const dialog = element
    if (!dialog) return
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  })

  /**
   * Chromium fires `close` at the next animation frame rather than when the dialog closes, so a
   * dialog cancelled and opened again within one frame receives the first close after it is open
   * again. Taken at its word, that late event shut the new dialog. Only a dialog that is actually
   * closed is reported closed.
   */
  function closed() {
    if (!element?.open) open = false
  }
</script>

<dialog
  bind:this={element}
  class:printable
  aria-labelledby={headingId}
  data-testid={testid || undefined}
  onclose={closed}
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
