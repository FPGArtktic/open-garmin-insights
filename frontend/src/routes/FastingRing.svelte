<script lang="ts">
  /**
   * The fasting counter's ring: hours toward a goal, and nothing else.
   *
   * Hand-written SVG like `Ring`, in a token of its own. It draws no stages -- no "fat burning",
   * no "ketosis", no "autophagy" -- because none of them is a measurement of this person (ADR
   * 0032). Past the goal it stays full; with no goal the track is empty and the time counts up.
   *
   * A picture, not a control, and not a live region: its label changes every second, which a
   * screen reader must not announce. The screen announces a start, an end and a goal reached.
   */
  import { formatDuration } from '../lib/i18n/index.svelte'

  let {
    elapsedS,
    fraction,
    label,
    caption = '',
    size = 208,
  }: {
    elapsedS: number
    /** 0 to 1, already clamped. */
    fraction: number
    /** What the ring shows, in words, for assistive technology. */
    label: string
    /** One short line under the time, such as the goal. */
    caption?: string
    size?: number
  } = $props()

  const stroke = 12
  const radius = $derived((size - stroke) / 2)
  const circumference = $derived(2 * Math.PI * radius)
  const dash = $derived(circumference * fraction)
</script>

<svg
  class="ring"
  width={size}
  height={size}
  viewBox={`0 0 ${size} ${size}`}
  role="img"
  aria-label={label}
  data-testid="fasting-ring"
  data-fraction={fraction.toFixed(3)}
>
  <circle
    cx={size / 2}
    cy={size / 2}
    r={radius}
    fill="none"
    stroke="var(--bg-sunken)"
    stroke-width={stroke}
  />
  {#if fraction > 0}
    <circle
      cx={size / 2}
      cy={size / 2}
      r={radius}
      fill="none"
      stroke="var(--fasting)"
      stroke-width={stroke}
      stroke-linecap="round"
      stroke-dasharray={`${dash} ${circumference}`}
      transform={`rotate(-90 ${size / 2} ${size / 2})`}
    />
  {/if}
  <text x="50%" y="46%" text-anchor="middle" dominant-baseline="central" class="time">
    {formatDuration(elapsedS)}
  </text>
  {#if caption}
    <text x="50%" y="62%" text-anchor="middle" dominant-baseline="central" class="caption">
      {caption}
    </text>
  {/if}
</svg>

<style>
  .ring {
    display: block;
    flex: none;
  }

  .time {
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
    font-size: var(--text-xl);
    font-weight: var(--weight-strong);
    fill: var(--text);
  }

  .caption {
    font-size: var(--text-sm);
    fill: var(--text-muted);
  }
</style>
