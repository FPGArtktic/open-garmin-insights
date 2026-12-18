<script lang="ts">
  /** A target bar: how much of a daily goal is used. Goes over 100% without breaking. */
  let {
    label,
    value,
    target,
    unit = '',
    tone = 'accent',
  }: {
    label: string
    value: number
    target: number
    unit?: string
    tone?: 'accent' | 'success' | 'warning' | 'danger'
  } = $props()

  const fraction = $derived(target > 0 ? value / target : 0)
  const percent = $derived(Math.min(100, Math.round(fraction * 100)))
  const over = $derived(fraction > 1)
</script>

<div class="bar-row">
  <div class="top">
    <span class="label">{label}</span>
    <span class="figures">
      <span class="num">{value}</span><span class="of">/</span><span class="num">{target}</span>
      {#if unit}<span class="unit">{unit}</span>{/if}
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
    <div class="fill {tone}" class:over style:width={`${percent}%`}></div>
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
