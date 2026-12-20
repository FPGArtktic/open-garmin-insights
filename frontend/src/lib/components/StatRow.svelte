<script lang="ts">
  /**
   * A compact row of figures. Values are set in mono with tabular figures and the unit is always
   * shown, because a number without its unit is not a measurement.
   */
  export type Stat = {
    label: string
    value: string
    unit?: string
    tone?: 'default' | 'accent' | 'muted'
  }

  let { stats }: { stats: Stat[] } = $props()
</script>

<dl class="stats">
  {#each stats as stat (stat.label)}
    <div class="stat">
      <dt>{stat.label}</dt>
      <dd class="value {stat.tone ?? 'default'}">
        <span class="num">{stat.value}</span>{#if stat.unit}<span class="unit">{stat.unit}</span>{/if}
      </dd>
    </div>
  {/each}
</dl>

<style>
  .stats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(148px, 1fr));
    gap: var(--space-4) var(--space-6);
    margin: 0;
  }

  .stat {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: var(--space-1);
    min-width: 0;
  }

  /*
   * The label wraps rather than being cut off. A truncated "AVERAGE HEART RA…" tells the reader
   * less than a figure with no label at all, and two short lines cost one line of height.
   */
  dt {
    color: var(--text-muted);
    font-size: var(--text-xs);
    text-transform: uppercase;
    letter-spacing: var(--tracking-wide);
    text-wrap: balance;
    hyphens: auto;
  }

  dd {
    margin: 0;
    display: flex;
    align-items: baseline;
    gap: var(--space-1);
    font-size: var(--text-xl);
    line-height: var(--leading-tight);
  }

  .accent { color: var(--accent); }
  .muted { color: var(--text-muted); }

  .unit {
    font-size: var(--text-sm);
    color: var(--text-muted);
    font-weight: var(--weight-normal);
  }
</style>
