<script lang="ts" module>
  /**
   * Whole seconds and up: the steps the default x formatter can tell apart.
   *
   * A chart whose x is not seconds passes its own list.
   */
  export const SECOND_STEPS = [
    1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 14_400, 43_200, 86_400,
  ]
</script>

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

  import { formatDuration, formatNumber, t } from '../i18n/index.svelte'
  import { getTheme } from '../theme.svelte'
  import { decimalsForSpan, decimalsForStep } from '../axis'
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
    /**
     * Formats a y value for the axis and the cursor.
     *
     * Left out, the chart formats the number itself and chooses the decimals rather than
     * rounding to whole ones: on the axis from the distance between the ticks uPlot settled on,
     * beside the cursor from the spread of the data.
     *
     * A caller that passes one is handed those same decimals as its second argument, and may
     * use them or ignore them. Ignoring them is how the speed chart came to print "8.7" three
     * times over: it asked for one decimal always, and over a span of four hundredths of a
     * km/h every tick rounds to the same tenth. A format that changes the scale -- the sleep
     * trend renders seconds as hours -- is right to ignore them, because the decimals belong to
     * the axis's units and not to its own.
     */
    format = undefined,
    /**
     * Formats an x value. The default reads x as elapsed seconds, which is what an activity's
     * charts send. A trend over days sends day numbers and formats them as dates instead, so the
     * axis is never a duration pretending to be a date.
     */
    xFormat = formatDuration,
    /** What the cursor calls the x value. Defaults to the elapsed time of an activity. */
    xLabel = '',
    /**
     * How the samples are drawn.
     *
     * `line` for a continuous signal: a heart-rate trace through an activity is one recording,
     * and joining its samples is reading it correctly. `points` for discrete measurements, one a
     * day, where a joining line would be a claim about the days in between that nobody made --
     * and would be indistinguishable from a trend line. `bars` for a sum per period -- a week's
     * distance, a day's energy -- which is a quantity, not a reading: the bar starts at zero,
     * and an empty period is a missing bar rather than a line diving to the axis.
     */
    marks = 'line',
    /**
     * Room either side of the first and last bar, in x units: half a period, so the outermost
     * bars are drawn whole instead of cut in half by the plot's edge. Ignored for other marks.
     */
    xPad = 0.5,
    /**
     * A fitted line through the samples, one value per x, or nothing.
     *
     * Separate from `y` on purpose. It is drawn only when the caller has one to draw, so "no
     * line below the minimum sample size" is something the reader can see rather than something
     * the documentation claims.
     */
    fit,
    /** What the cursor calls the fit. */
    fitLabel = '',
    /**
     * The increments the x axis may step by, in the x scale's own units.
     *
     * Defaults to whole seconds and up, because the default formatter resolves to the second:
     * left to choose freely, uPlot steps by a fifth of a second across a short activity and five
     * ticks in a row all format as "0:01". The same fault in the other unit reads "Dec 17,
     * Dec 17, Dec 18, Dec 18" over five days. A tick the reader cannot tell from its neighbour
     * is not a scale, so the steps and the formatter have to agree about the smallest unit.
     */
    xIncrs = SECOND_STEPS,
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
    /**
     * Dragging across the plot selects a stretch instead of zooming into it, and the stretch
     * stays drawn until `selection` is cleared. Off everywhere but an activity's own charts,
     * which share one selection between them.
     */
    selectable = false,
    /** The stretch to draw, in x units, or nothing. Applied without rebuilding the chart. */
    selection = null,
    /** Called with the stretch the reader dragged across, in x units. */
    onselect = undefined,
    /**
     * Where the data really ends, past the last drawn x. Each drawn point of an aggregated
     * series is its bucket's first time, so a drag to the right edge stops short of the last
     * record unless it is told where the end is.
     */
    xEnd = undefined,
  }: {
    label: string
    unit: string
    x: number[]
    y: Point[]
    colour?: string
    inverted?: boolean
    format?: ((value: number, decimals: number) => string) | undefined
    xFormat?: (value: number) => string
    xLabel?: string
    marks?: 'line' | 'points' | 'bars'
    xPad?: number
    xIncrs?: number[]
    fit?: Point[]
    fitLabel?: string
    bands?: Band[]
    height?: number
    caption?: boolean
    selectable?: boolean
    selection?: { start: number; end: number } | null
    onselect?: ((range: { start: number; end: number }) => void) | undefined
    xEnd?: number | undefined
  } = $props()

  let host = $state<HTMLDivElement | null>(null)
  let chart: uPlot | null = null

  /** The stretch the reader dragged across, handed to `onselect` in x units. */
  function reportSelect(u: uPlot): void {
    const { left, width } = u.select
    if (width < 1) return
    const plotWidth = u.bbox.width / uPlot.pxRatio
    const first = x[0] ?? 0
    const start = left <= 1 ? first : u.posToVal(left, 'x')
    const atEnd = left + width >= plotWidth - 1
    const end = atEnd && xEnd != null ? xEnd : u.posToVal(left + width, 'x')
    onselect?.({ start: Math.max(first, start), end: Math.max(start, end) })
  }

  /**
   * Draw `range` over *u*'s canvas, or take the drawn one away.
   *
   * Called from uPlot's own `ready` and `setSize` hooks as well as on a new selection, because
   * uPlot settles its scales in a microtask after it is built: a selection drawn straight after
   * a rebuild -- a theme or a language change -- found no scale and was dropped. Measured: all
   * four charts of an activity lost it on one theme toggle.
   */
  function paintSelection(u: uPlot | null, range: { start: number; end: number } | null): void {
    if (!u) return
    const min = u.scales.x?.min
    const max = u.scales.x?.max
    if (min == null || max == null) return
    if (!range) {
      u.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false)
      return
    }
    const left = u.valToPos(Math.max(range.start, min), 'x')
    const right = u.valToPos(Math.min(range.end, max), 'x')
    const height = u.bbox.height / uPlot.pxRatio
    u.setSelect({ left, top: 0, width: Math.max(0, right - left), height }, false)
  }

  /** Draw the current selection again, from inside one of uPlot's own hooks. */
  const repaint = (u: uPlot) => paintSelection(u, selection)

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

    /** One y value as the cursor shows it: the caller's format, or the data's own precision. */
    const showY = (value: number) => {
      const decimals = decimalsForSpan(y)
      return format?.(value, decimals) ?? formatNumber(value, decimals)
    }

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
      // Room on the right for the last tick's label. The final tick can sit on the final sample,
      // and a centred label there runs half off the canvas and is clipped: "Dec 21" renders as
      // "Dec" and "0:02" as "0:0".
      padding: [8, 28, 0, 0],
      legend: { show: false },
      // uPlot's own drag zooms the x scale on release. A selectable chart keeps the rectangle
      // and reports it instead, because the point is to read a figure off a stretch rather than
      // to magnify it.
      cursor: {
        y: false,
        points: { size: 6 },
        ...(selectable ? { drag: { x: true, y: false, setScale: false } } : {}),
      },
      scales: {
        x: {
          time: false,
          ...(marks === 'bars'
            ? { range: (_u: uPlot, min: number, max: number) => [min - xPad, max + xPad] }
            : {}),
        },
        y: {
          dir: inverted ? -1 : 1,
          // A bar measures from zero, so zero is always on the axis: a range that started at
          // the shortest bar would make a week of 40 km look like nothing beside one of 45.
          ...(marks === 'bars'
            ? {
                range: (_u: uPlot, min: number, max: number) =>
                  uPlot.rangeNum(Math.min(0, min), Math.max(0, max), 0.1, true),
              }
            : {}),
        },
      },
      axes: [
        // `space` is the least room uPlot may leave between two ticks. Its default of 50 px fits
        // about six characters of the 11 px mono face, and every x label here is longer than
        // that: "1:23:45" is seven and a date is more. Measured on the Recovery screen, the
        // default drew dates on top of each other into unreadable mush.
        { ...axisBase, values: axisValues, space: 86, incrs: xIncrs },
        {
          ...axisBase,
          size: 56,
          // The x axis above pins its own increments, so its ticks can never fall closer
          // together than its labels can tell apart. The y axis cannot: the range comes from
          // the data and the format comes from the caller, so uPlot is free to step in halves
          // under a format that rounds. `faithfulLabels` is where that is caught.
          values: (_u: uPlot, splits: number[], _axis: number, _space: number, step: number) =>
            splits.map((value) => {
              const decimals = decimalsForStep(step)
              return format?.(value, decimals) ?? formatNumber(value, decimals)
            }),
        },
      ],
      hooks: {
        draw: [paintBands],
        ...(selectable
          ? { setSelect: [reportSelect], ready: [repaint], setSize: [repaint] }
          : {}),
      },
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
          // `paths: () => null` leaves uPlot drawing the points and no path between them.
          ...(marks === 'points'
            ? { paths: () => null, points: { show: true, size: 5 } }
            : marks === 'bars'
              ? {
                  paths: uPlot.paths.bars!({ size: [0.7, 48], gap: 1 }),
                  fill: stroke,
                  points: { show: false },
                }
              : {}),
          value: (_u: uPlot, v: number | null) => (v == null ? '' : `${showY(v)} ${unit}`),
        },
        ...(fit
          ? [
              {
                label: fitLabel || label,
                stroke,
                width: 2,
                dash: [6, 4],
                points: { show: false },
                value: (_u: uPlot, v: number | null) =>
                  v == null ? '' : `${showY(v)} ${unit}`,
              },
            ]
          : []),
      ],
    }

    const data = fit ? [x, y, fit] : [x, y]
    chart = new uPlot(options, data as unknown as uPlot.AlignedData, host)
    if (selectable) {
      // uPlot's own double click hides its rectangle without telling anyone, which would leave
      // this chart blank while the others and the panel keep the stretch. Its listener was
      // added first, so this one runs after it and puts the shared selection back.
      const drawnOn = chart
      drawnOn.over.addEventListener('dblclick', () => repaint(drawnOn))
    }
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
    void marks
    void xPad
    void xIncrs
    void fit
    void fitLabel
    void selectable
    void xEnd
    build()
  })

  // Apart from the build above: a new selection moves a rectangle, it does not repaint a chart.
  // A chart not yet settled is skipped here and drawn by its `ready` hook instead.
  $effect(() => {
    const range = selection
    if (selectable) paintSelection(chart, range)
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

  .plot :global(.u-select) {
    background: var(--accent-subtle);
    box-shadow:
      inset var(--border-width) 0 0 var(--accent),
      inset calc(-1 * var(--border-width)) 0 0 var(--accent);
  }
</style>
