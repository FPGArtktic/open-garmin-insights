<script lang="ts">
  /**
   * A progress ring, hand-written SVG. Small enough not to justify a chart library, and it keeps
   * the chart bundle off screens that only show a ring.
   */
  let {
    label,
    value,
    target,
    unit = '',
    size = 96,
  }: { label: string; value: number; target: number; unit?: string; size?: number } = $props()

  const stroke = 8
  const radius = $derived((size - stroke) / 2)
  const circumference = $derived(2 * Math.PI * radius)
  const fraction = $derived(target > 0 ? Math.min(1, value / target) : 0)
  const dash = $derived(circumference * fraction)
  const percent = $derived(Math.round((target > 0 ? value / target : 0) * 100))
</script>

<figure class="ring" style:width={`${size}px`}>
  <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img"
       aria-label={`${label}: ${percent}%`}>
    <circle
      cx={size / 2} cy={size / 2} r={radius}
      fill="none" stroke="var(--bg-sunken)" stroke-width={stroke}
    />
    <circle
      cx={size / 2} cy={size / 2} r={radius}
      fill="none" stroke="var(--accent)" stroke-width={stroke} stroke-linecap="round"
      stroke-dasharray={`${dash} ${circumference}`}
      transform={`rotate(-90 ${size / 2} ${size / 2})`}
    />
    <text x="50%" y="50%" text-anchor="middle" dominant-baseline="central" class="value">
      {percent}%
    </text>
  </svg>
  <figcaption>
    {label}
    <span class="detail"><span class="num">{value}</span> / <span class="num">{target}</span>
      {#if unit}{unit}{/if}</span>
  </figcaption>
</figure>

<style>
  .ring {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--space-2);
    margin: 0;
  }

  .value {
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
    font-size: var(--text-md);
    font-weight: var(--weight-strong);
    fill: var(--text);
  }

  figcaption {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--space-1);
    font-size: var(--text-sm);
    text-align: center;
  }

  .detail {
    color: var(--text-muted);
    font-size: var(--text-xs);
  }
</style>
