<script lang="ts">
  import type { Snippet } from 'svelte'
  import Icon from './Icon.svelte'

  /** Shown when a screen has no data yet. No illustration: a sentence and, at most, one action. */
  let {
    title,
    body = '',
    action,
    testid = '',
  }: {
    title: string
    body?: string
    action?: Snippet
    /** Names this state for a test, so a suite need not match on a sentence it translates. */
    testid?: string
  } = $props()
</script>

<div class="state" data-testid={testid || undefined}>
  <Icon name="info" size={20} />
  <div class="text">
    <p class="title">{title}</p>
    {#if body}<p class="body">{body}</p>{/if}
  </div>
  {#if action}<div class="action">{@render action()}</div>{/if}
</div>

<style>
  .state {
    display: flex;
    align-items: flex-start;
    gap: var(--space-3);
    padding: var(--space-6) var(--space-4);
    color: var(--text-muted);
  }

  .text {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }

  .title {
    color: var(--text);
    font-weight: var(--weight-strong);
  }

  .body {
    font-size: var(--text-sm);
  }

  .action {
    margin-left: auto;
  }
</style>
