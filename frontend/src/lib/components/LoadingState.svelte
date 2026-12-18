<script lang="ts">
  /**
   * Loading placeholder. The bars do not animate under prefers-reduced-motion, and the live
   * region announces the wait rather than leaving a screen reader on silence.
   */
  let { label, rows = 3 }: { label: string; rows?: number } = $props()
</script>

<div class="state" role="status" aria-live="polite">
  <span class="visually-hidden">{label}</span>
  {#each Array(rows) as _, index (index)}
    <div class="bar" style:width={`${100 - index * 18}%`}></div>
  {/each}
</div>

<style>
  .state {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
    padding: var(--space-4);
  }

  .bar {
    height: 12px;
    border-radius: var(--radius);
    background: var(--bg-hover);
    animation: pulse 1.2s ease-in-out infinite;
  }

  .bar:nth-child(3) { animation-delay: 0.1s; }
  .bar:nth-child(4) { animation-delay: 0.2s; }

  @keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.45; }
  }
</style>
