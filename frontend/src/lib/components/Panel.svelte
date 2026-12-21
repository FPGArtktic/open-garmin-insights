<script lang="ts">
  import type { Snippet } from 'svelte'

  /**
   * A titled section. One level only: a panel never contains another panel, which is what makes
   * a screen read as a dense report rather than a stack of cards.
   */
  let {
    title = '',
    description = '',
    actions,
    children,
    testid = '',
    /** True while the panel's contents are being replaced, so a reader is told rather than shown
     * a screen that looks settled and is not. */
    busy = false,
  }: {
    title?: string
    description?: string
    actions?: Snippet
    children: Snippet
    /**
     * Names this panel for a test. A screenshot of "the panel" taken without one is a picture of
     * whatever sits at the top of the page, which on a screen of four panels is the wrong three
     * times out of four.
     */
    testid?: string
    busy?: boolean
  } = $props()
</script>

<section class="panel" data-testid={testid || undefined} aria-busy={busy || undefined}>
  {#if title || actions}
    <header>
      <div class="heading">
        {#if title}<h2>{title}</h2>{/if}
        {#if description}<p class="description">{description}</p>{/if}
      </div>
      {#if actions}<div class="actions">{@render actions()}</div>{/if}
    </header>
  {/if}
  <div class="body">{@render children()}</div>
</section>

<style>
  .panel {
    border: var(--border-width) solid var(--border);
    border-radius: var(--radius);
    background: var(--bg-raised);
    box-shadow: var(--shadow-raised);
  }

  header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: var(--space-4);
    padding: var(--space-3) var(--space-4);
    border-bottom: var(--border-width) solid var(--border);
  }

  .heading {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }

  .description {
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .actions {
    display: flex;
    gap: var(--space-2);
  }

  .body {
    padding: var(--space-4);
  }
</style>
