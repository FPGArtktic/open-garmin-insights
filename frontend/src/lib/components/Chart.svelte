<script lang="ts">
  /**
   * One metric against elapsed time, drawn with uPlot.
   *
   * uPlot paints on a canvas, and a canvas cannot resolve `var(--token)`, so every colour is read
   * out of the computed style and the chart is rebuilt when the theme changes. Nothing here hard
   * codes a colour; the tokens stay the single source.
   *
   * uPlot is imported statically, but this component is only ever reached from a lazily loaded
   * screen, so the library lands in that screen's chunk and never in the entry bundle.
   */
  import { onMount } from 'svelte'
  import uPlot from 'uplot'
  import 'uplot/dist/uPlot.min.css'

  import { formatDuration, t } from '../i18n/index.svelte'
  import { getTheme } from '../theme.svelte'
  import type { Band } from '../zones'

  type Point = number | null

  let {
    label,
    unit,
    x,
    y,
    colour = 'var(--sport-other)',
    /** Pace reads downwards: a smaller number is faster, so the axis is inverted. */
    inverted = false,
    /** Formats a y value for the axis and the cursor. Defaults to a plain number. */
    format = (value: number) => String(Math.round(value)),
    /**
     * Formats an x value. The default reads x as elapsed seconds, which is what an activity's
     * charts send. A trend over days sends day numbers and formats them as dates instead, so the
     * axis is never a duration pretending to be a date.
     */
    xFormat = formatDuration,
    /** What the cursor calls the x value. Defaults to the elapsed time of an activity. */
    xLabel = '',
    /**
     * Value ranges that colour the trace, lowest first. With bands the line takes each band's
     * colour where it passes through that range, instead of one colour for the whole series, and
     * the ranges are washed in behind it. Used for heart-rate zones.
     */
    bands = [],
    height = 180,
    /**
     * Whether to draw the chart's own caption. Off for a chart whose surroundings already name
     * it: a heading repeated directly under itself is noise, not emphasis. `label` is still
     * required either way -- the cursor reads it.
     */
    caption = true,
  }: {
    label: string
    unit: string
    x: number[]
    y: Point[]
    colour?: string
    inverted?: boolean
    format?: (value: number) => string
    xFormat?: (value: number) => string
    xLabel?: string
    bands?: Band[]
    height?: number
    caption?: boolean
  } = $props()

  let host = $state<HTMLDivElement | null>(null)
  let chart: uPlot | null = null

  /** A token reference resolved against the document, since a canvas cannot read one. */
  function resolve(value: string): string {
    const match = /^var\((--[a-z0-9-]+)\)$/.exec(value.trim())
    if (!match) return value
    const name = match[1] ?? ''
    const resolved = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
    return resolved || '#888888'
  }

  function build(): void {
    if (!host) return
    chart?.destroy()
    chart = null

    const stroke = resolve(colour)
    const axis = resolve('var(--text-muted)')
    const grid = resolve('var(--border)')
    const font = `11px ${resolve('var(--font-mono)') || 'monospace'}`

    const axisBase = {
      stroke: axis,
      font,
      grid: { stroke: grid, width: 1 },
      ticks: { stroke: grid, width: 1 },
    }

    const axisValues = (_u: uPlot, splits: number[]) => splits.map((s) => xFormat(s))

    const resolvedBands = bands.map((band) => ({ ...band, colour: resolve(band.colour) }))

    /**
     * A stroke that changes colour with its own value.
     *
     * uPlot calls this at draw time, when the scale is known, so the stops can be placed at the
     * zone boundaries in canvas pixels. Each boundary gets two stops at the same position, which
     * makes the change a step rather than a blend: a reading is in one zone or the next, never
     * halfway between them.
     */
    function zoneStroke(u: uPlot): CanvasGradient | string {
      const scale = u.scales.y
      if (!resolvedBands.length || scale?.min == null || scale?.max == null) return stroke
      const { min, max } = scale
      const gradient = u.ctx.createLinearGradient(
        0,
        u.valToPos(max, 'y', true),
        0,
        u.valToPos(min, 'y', true),
      )
      const at = (value: number) => Math.min(1, Math.max(0, (max - value) / (max - min)))
      for (const band of resolvedBands) {
        const top = band.to == null ? min - 1 : band.to
        gradient.addColorStop(at(top), band.colour)
        gradient.addColorStop(at(band.from), band.colour)
      }
      return gradient
    }

    /** The same ranges washed in behind the trace, so a zone is visible where the line is not. */
    function paintBands(u: uPlot): void {
      if (!resolvedBands.length) return
      const top_of_scale = u.scales.y?.max
      const { ctx } = u
      const { left, top, width, height: plotHeight } = u.bbox
      ctx.save()
      ctx.globalAlpha = 0.08
      for (const band of resolvedBands) {
        const upper = band.to ?? top_of_scale
        if (upper == null) continue
        const y0 = u.valToPos(upper, 'y', true)
        const y1 = u.valToPos(band.from, 'y', true)
        const bandTop = Math.max(top, Math.min(y0, y1))
        const bandBottom = Math.min(top + plotHeight, Math.max(y0, y1))
        if (bandBottom <= bandTop) continue
        ctx.fillStyle = band.colour
        ctx.fillRect(left, bandTop, width, bandBottom - bandTop)
      }
      ctx.restore()
    }

    const options: uPlot.Options = {
      width: host.clientWidth || 640,
      height,
      padding: [8, 8, 0, 0],
      legend: { show: false },
      cursor: { y: false, points: { size: 6 } },
      scales: { x: { time: false }, y: { dir: inverted ? -1 : 1 } },
      axes: [
        // `space` is the least room uPlot may leave between two ticks. Its default of 50 px fits
        // about six characters of the 11 px mono face, and every x label here is longer than
        // that: "1:23:45" is seven and a date is more. Measured on the Recovery screen, the
        // default drew dates on top of each other into unreadable mush.
        { ...axisBase, values: axisValues, space: 86 },
        {
          ...axisBase,
          size: 56,
          values: (_u: uPlot, splits: number[]) => splits.map((s) => format(s)),
        },
      ],
      hooks: { draw: [paintBands] },
      series: [
        {
          label: xLabel || t('activity.elapsedTime'),
          value: (_u: uPlot, v: number | null) => (v == null ? '' : xFormat(v)),
        },
        {
          label: `${label} (${unit})`,
          stroke: resolvedBands.length ? zoneStroke : stroke,
          width: 1.5,
          spanGaps: false,
          value: (_u: uPlot, v: number | null) => (v == null ? '' : `${format(v)} ${unit}`),
        },
      ],
    }

    chart = new uPlot(options, [x, y] as unknown as uPlot.AlignedData, host)
  }

  onMount(() => {
    let frame = 0
    const observer = new ResizeObserver(() => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => {
        if (chart && host) chart.setSize({ width: host.clientWidth, height })
      })
    })
    if (host) observer.observe(host)
    return () => {
      cancelAnimationFrame(frame)
      observer.disconnect()
      chart?.destroy()
      chart = null
    }
  })

  // Rebuilt on a theme change: the stroke already on the canvas cannot be restyled.
  $effect(() => {
    getTheme()
    void x
    void y
    void colour
    void unit
    void label
    void inverted
    void bands
    void xFormat
    void xLabel
    build()
  })
</script>

<figure>
  {#if caption}
    <figcaption>
      <span class="label">{label}</span>
      <span class="unit">{unit}</span>
    </figcaption>
  {/if}
  <div class="plot" bind:this={host} style:min-height="{height}px"></div>
</figure>

<style>
  figure {
    margin: 0;
  }

  figcaption {
    display: flex;
    align-items: baseline;
    gap: var(--space-2);
    margin-bottom: var(--space-1);
  }

  .label {
    font-size: var(--text-sm);
    font-weight: var(--weight-medium);
    color: var(--text);
  }

  .unit {
    font-family: var(--font-mono);
    font-size: var(--text-xs);
    color: var(--text-muted);
  }

  .plot {
    width: 100%;
  }

  /* uPlot sets its own font-family on the legend and tooltip; the tokens win. */
  .plot :global(.u-wrap) {
    font-family: var(--font-mono);
  }
</style>
