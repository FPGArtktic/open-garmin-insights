<script lang="ts">
  /** A target bar: how much of a daily goal is used. Goes over 100% without breaking. */
  let {
    label,
    value,
    target,
    unit = '',
    tone = 'accent',
    /**
     * Replaces the `value / target` figures **and the unit**. A share of a total is often read as
     * a duration or a percentage rather than as two numbers, and the bar itself already shows the
     * proportion.
     *
     * The unit goes with them because a written-out figure puts its unit between the numbers --
     * "73.0 / 140 g" -- and appending `unit` as well printed "73.0 / 140 g g" on the diary.
     * Suppressing it here rather than asking every caller to drop a prop it already passes for
     * the default case: two props that look independent and are not is a trap for the next one.
     */
    figures = '',
    /** Overrides the tone's fill. For a scale, where the colour carries a value. */
    colour = '',
  }: {
    label: string
    value: number
    target: number
    unit?: string
    tone?: 'accent' | 'success' | 'warning' | 'danger'
    figures?: string
    colour?: string
  } = $props()

  const fraction = $derived(target > 0 ? value / target : 0)
  const percent = $derived(Math.min(100, Math.round(fraction * 100)))
  const over = $derived(fraction > 1)
</script>

<div class="bar-row">
  <div class="top">
    <span class="label">{label}</span>
    <span class="figures">
      {#if figures}
        <span class="num">{figures}</span>
      {:else}
        <span class="num">{value}</span><span class="of">/</span><span class="num">{target}</span>
      {/if}
      {#if unit && !figures}<span class="unit">{unit}</span>{/if}
    </span>
  </div>
  <div
    class="track"
    role="progressbar"
    aria-valuenow={value}
    aria-valuemin="0"
    aria-valuemax={target}
    aria-label={label}
  >
    <div
      class="fill {tone}"
      class:over
      style:width={`${percent}%`}
      style:background={colour || null}
    ></div>
  </div>
</div>

<style>
  .bar-row {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }

  .top {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: var(--space-3);
  }

  .label {
    font-size: var(--text-sm);
  }

  .figures {
    font-size: var(--text-sm);
  }

  .of,
  .unit {
    color: var(--text-subtle);
  }

  .track {
    height: 6px;
    border-radius: var(--radius-full);
    background: var(--bg-sunken);
    overflow: hidden;
  }

  .fill {
    height: 100%;
    border-radius: var(--radius-full);
    transition: width var(--duration) var(--easing);
  }

  .accent { background: var(--accent); }
  .success { background: var(--success); }
  .warning { background: var(--warning); }
  .danger { background: var(--danger); }
  .fill.over { background: var(--warning); }
</style>
