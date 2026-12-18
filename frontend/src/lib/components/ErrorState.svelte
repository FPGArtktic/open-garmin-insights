<script lang="ts">
  import type { Snippet } from 'svelte'
  import Icon from './Icon.svelte'

  /**
   * An error the user can act on. The backend sends a code; the wording comes from the
   * translation files, so this component never builds a sentence itself.
   */
  let {
    title,
    message = '',
    action,
  }: { title: string; message?: string; action?: Snippet } = $props()
</script>

<div class="state" role="alert">
  <Icon name="alert" size={20} />
  <div class="text">
    <p class="title">{title}</p>
    {#if message}<p class="message">{message}</p>{/if}
  </div>
  {#if action}<div class="action">{@render action()}</div>{/if}
</div>

<style>
  .state {
    display: flex;
    align-items: flex-start;
    gap: var(--space-3);
    padding: var(--space-4);
    border: var(--border-width) solid var(--danger);
    border-radius: var(--radius);
    background: var(--danger-subtle);
    color: var(--danger);
  }

  .text {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }

  .title {
    font-weight: var(--weight-strong);
  }

  .message {
    color: var(--text);
    font-size: var(--text-sm);
  }

  .action {
    margin-left: auto;
  }
</style>
