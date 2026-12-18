<script lang="ts">
  import Panel from '../lib/components/Panel.svelte'
  import EmptyState from '../lib/components/EmptyState.svelte'
  import { t } from '../lib/i18n/index.svelte'

  /**
   * The shell for a screen that has no feature behind it yet. Every screen must have an empty,
   * a loading and an error state from the start, so the placeholder shows the empty one honestly
   * rather than pretending there is data.
   */
  let { titleKey, note = '' }: { titleKey: string; note?: string } = $props()
</script>

<div class="screen">
  <Panel title={t(titleKey)} description={note}>
    <EmptyState title={t('state.emptyTitle')} body={t('state.emptyBody')} />
  </Panel>
</div>

<style>
  .screen {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }
</style>
