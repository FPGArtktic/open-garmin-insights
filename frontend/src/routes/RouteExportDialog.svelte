<script lang="ts">
  /**
   * Exporting the route as a video or a still image (ADR 0028).
   *
   * Says what the file will hold before anything is drawn, renders in this tab frame by frame
   * with progress and a way to stop, and hands the finished file to the server, which writes it
   * into the exports folder and says where. Loaded only when the person asks for it, so none of
   * this weighs on the activity screen.
   */
  import { ApiError, saveRouteExport, type RouteAnswer, type RouteExportAnswer } from '../lib/api'
  import Button from '../lib/components/Button.svelte'
  import ProgressBar from '../lib/components/ProgressBar.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import { formatDate, formatDuration, getLanguage, t } from '../lib/i18n/index.svelte'
  import { drawFrame, fontsUsed, type Figure, type Palette, type Words } from '../lib/routeVideo/draw'
  import { canvasPng, Cancelled, encodeMp4, mp4Config, recordWebm, webmType } from '../lib/routeVideo/encode'
  import { figuresShown, valuesAt, type FigureKey } from '../lib/routeVideo/figures'
  import { buildTrack } from '../lib/routeVideo/geometry'
  import {
    DIMENSIONS,
    DURATIONS_S,
    EXPORT_SIZES,
    layoutOf,
    planFrames,
    type ExportSize,
    type Frame,
  } from '../lib/routeVideo/scene'
  import { measureOf, sportLabel } from '../lib/sport'
  import {
    formatDistance,
    formatElevation,
    formatPace,
    formatSpeed,
    formatSwimPace,
  } from '../lib/units.svelte'
  import OpenFolder from './OpenFolder.svelte'

  let {
    open = $bindable(false),
    activityId,
    answer,
    colour,
    sport,
    subSport,
    localDate,
  }: {
    open?: boolean
    activityId: string
    answer: RouteAnswer
    /** A CSS value, normally `var(--sport-...)`; resolved to a colour before the canvas sees it. */
    colour: string
    sport: string
    subSport: string | null
    localDate: string
  } = $props()

  type Kind = 'video' | 'image'
  type Phase = 'choose' | 'rendering' | 'saving' | 'done' | 'failed'

  let element = $state<HTMLDialogElement | null>(null)
  let canvas = $state<HTMLCanvasElement | null>(null)
  // Strings, because a select binds strings; read through `chosenKind` and `chosenSize`.
  let kind = $state<string>('video')
  let size = $state<string>('portrait')
  let seconds = $state('15')
  let phase = $state<Phase>('choose')
  let done = $state(0)
  let total = $state(0)
  let result = $state<RouteExportAnswer | null>(null)
  let failure = $state('')
  /** What this browser can make: an MP4, a WebM recorded in real time, or no video at all. */
  let method = $state<'mp4' | 'webm' | 'none' | null>(null)
  let controller: AbortController | null = null
  const headingId = `route-export-${Math.random().toString(36).slice(2, 9)}`

  const track = $derived(buildTrack(answer))
  const measure = $derived(measureOf(sport))
  const radius = $derived(formatDistance(answer.privacy_radius_m))
  const busy = $derived(phase === 'rendering' || phase === 'saving')
  const chosenKind = $derived<Kind>(kind === 'image' ? 'image' : 'video')
  const chosenSize = $derived<ExportSize>(
    EXPORT_SIZES.find((candidate) => candidate === size) ?? 'portrait',
  )

  $effect(() => {
    const dialog = element
    if (!dialog) return
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  })

  /** Ask the browser once, when the dialog first opens, which way it can make a video. */
  $effect(() => {
    if (!open || method !== null) return
    const { width, height } = DIMENSIONS.portrait
    void mp4Config(width, height).then((config) => {
      method = config ? 'mp4' : webmType() ? 'webm' : 'none'
      if (method === 'none') kind = 'image'
    })
  })

  /** Show the last frame of the chosen size as a preview whenever the choice changes. */
  $effect(() => {
    const target = canvas
    const chosen = chosenSize
    if (!open || !target || !track || busy) return
    void (async () => {
      const layout = layoutOf(chosen)
      target.width = layout.width
      target.height = layout.height
      await loadFonts(chosen)
      const [last] = planFrames(track, chosen, 0)
      const context = target.getContext('2d')
      if (context && last) drawFrame(context, layout, track, last, palette(), words())
    })()
  })

  function closed() {
    if (!element?.open) {
      controller?.abort()
      open = false
    }
  }

  async function loadFonts(chosen: ExportSize) {
    // `document.fonts.ready` waits only for faces the page has already used; ask for each one.
    await Promise.all(fontsUsed(layoutOf(chosen)).map((face) => document.fonts.load(face)))
  }

  /** The tokens, resolved to colours a canvas understands. */
  function palette(): Palette {
    const host = element ?? document.body
    const resolve = (value: string) => {
      const probe = document.createElement('span')
      probe.style.color = value
      host.append(probe)
      const resolved = getComputedStyle(probe).color
      probe.remove()
      return resolved
    }
    return {
      background: resolve('var(--bg)'),
      ground: resolve('var(--bg-sunken)'),
      text: resolve('var(--text)'),
      muted: resolve('var(--text-muted)'),
      ahead: resolve('var(--border-strong)'),
      sport: resolve(colour),
    }
  }

  /** A rate, or the unit with a dash when it is not known: never a speed of 0. */
  function rate(speed: number | null): { value: string; unit: string } {
    const format =
      measure === 'swimPace' ? formatSwimPace : measure === 'pace' ? formatPace : formatSpeed
    return speed === null ? { value: '–', unit: format(1).unit } : format(speed)
  }

  function labelOf(key: FigureKey): string {
    if (key === 'distance') return t('activity.distance')
    if (key === 'moving') return t('activity.movingTime')
    if (key === 'ascent') return t('activity.elevationGain')
    return measure === 'speed' ? t('activity.avgSpeed') : t('activity.avgPace')
  }

  function figureOf(key: FigureKey, value: number | null): Figure {
    const label = labelOf(key)
    if (key === 'average') return { label, ...rate(value) }
    if (key === 'moving') return { label, value: value === null ? '–' : formatDuration(value), unit: '' }
    const measured = key === 'distance' ? formatDistance(value ?? 0) : formatElevation(value ?? 0)
    return { label, value: value === null ? '–' : measured.value, unit: measured.unit }
  }

  /** The words of every frame; which figures and their values come from `figures.ts`. */
  function words(): Words {
    const shown = figuresShown(answer.totals)
    return {
      title: sportLabel(sport, subSport),
      date: formatDate(localDate, 'long'),
      figures: (frame: Frame): Figure[] => {
        const values = valuesAt(answer.totals, frame.place.counters, frame.finale)
        return shown.map((key) => figureOf(key, values[key]))
      },
    }
  }

  const figureNames = $derived(
    new Intl.ListFormat(getLanguage(), { type: 'conjunction' }).format(
      figuresShown(answer.totals).map((key) => labelOf(key).toLocaleLowerCase(getLanguage())),
    ),
  )

  async function render() {
    const target = canvas
    if (!target || !track || busy) return
    controller = new AbortController()
    const signal = controller.signal
    failure = ''
    result = null
    done = 0
    const chosen = chosenSize
    const layout = layoutOf(chosen)
    target.width = layout.width
    target.height = layout.height
    const context = target.getContext('2d')
    if (!context) return
    phase = 'rendering'
    try {
      await loadFonts(chosen)
      const colours = palette()
      const text = words()
      const frames = planFrames(track, chosen, chosenKind === 'image' ? 0 : Number(seconds))
      total = frames.length
      const draw = (index: number) => {
        const frame = frames[index]
        if (frame) drawFrame(context, layout, track, frame, colours, text)
      }
      const progress = (count: number) => (done = count)
      let file: Blob
      if (chosenKind === 'image') {
        draw(0)
        done = 1
        file = await canvasPng(target)
      } else {
        const config = method === 'mp4' ? await mp4Config(layout.width, layout.height) : null
        const webm = webmType()
        if (config) {
          try {
            file = await encodeMp4(target, config, frames.length, draw, progress, signal)
          } catch (error) {
            // An encoder that fails part-way is worth one more try the slower way.
            if (error instanceof Cancelled || !webm) throw error
            done = 0
            file = await recordWebm(target, webm, frames.length, draw, progress, signal)
          }
        } else if (webm) {
          file = await recordWebm(target, webm, frames.length, draw, progress, signal)
        } else {
          throw new Error('no_video')
        }
      }
      phase = 'saving'
      result = await saveRouteExport(activityId, chosen, file)
      phase = 'done'
    } catch (error) {
      if (error instanceof Cancelled) {
        phase = 'choose'
        return
      }
      failure = error instanceof ApiError ? t(`error.${error.code}`) : t('route.renderFailed')
      phase = 'failed'
    } finally {
      controller = null
    }
  }

  function stop() {
    controller?.abort()
  }

  function close() {
    controller?.abort()
    open = false
  }
</script>

<dialog
  bind:this={element}
  aria-labelledby={headingId}
  data-testid="route-export"
  onclose={closed}
  oncancel={(event) => {
    // Escape while drawing stops the drawing rather than leaving it running behind a closed box.
    if (busy) {
      event.preventDefault()
      stop()
    } else open = false
  }}
>
  <h2 id={headingId}>{t('route.exportTitle')}</h2>
  <div class="body">
    <div class="holds" data-testid="route-export-holds">
      <p>{t('route.holds')}</p>
      <ul>
        {#if answer.privacy_radius_m > 0}
          <li>{t('route.holdsRoute', { distance: `${radius.value} ${radius.unit}` })}</li>
        {:else}
          <li class="warning">{t('route.holdsEverything')}</li>
        {/if}
        {#if answer.privacy_radius_m > 0}
          <li>{t('route.holdsFiguresDrawn', { figures: figureNames })}</li>
        {:else}
          <li>{t('route.holdsFigures', { figures: figureNames })}</li>
        {/if}
      </ul>
      <p>{t('route.holdsNot')}</p>
    </div>

    <div class="choices">
      <SelectField
        label={t('route.exportWhat')}
        bind:value={kind}
        disabled={busy}
        testid="route-export-kind"
        options={[
          ...(method === 'none' ? [] : [{ value: 'video', label: t('route.exportVideo') }]),
          { value: 'image', label: t('route.exportImage') },
        ]}
      />
      <SelectField
        label={t('route.exportSize')}
        bind:value={size}
        disabled={busy}
        testid="route-export-size"
        options={EXPORT_SIZES.map((s) => ({
          value: s,
          label: t(`route.size_${s}`, { width: DIMENSIONS[s].width, height: DIMENSIONS[s].height }),
        }))}
      />
      {#if chosenKind === 'video'}
        <SelectField
          label={t('route.exportLength')}
          bind:value={seconds}
          disabled={busy}
          testid="route-export-length"
          options={DURATIONS_S.map((d) => ({ value: String(d), label: t('route.seconds', { count: d }) }))}
        />
      {/if}
    </div>

    {#if chosenKind === 'video' && method === 'webm'}
      <p class="note" data-testid="route-export-realtime">{t('route.realTime')}</p>
    {:else if method === 'none'}
      <p class="note" data-testid="route-export-novideo">{t('route.noVideo')}</p>
    {/if}

    <canvas
      bind:this={canvas}
      class="preview"
      class:wide={chosenSize === 'landscape'}
      aria-label={t('route.preview')}
      data-testid="route-export-preview"
    ></canvas>

    {#if phase === 'rendering' || phase === 'saving'}
      <div data-testid="route-export-progress">
        <ProgressBar
          label={phase === 'saving' ? t('route.saving') : t('route.rendering')}
          value={done}
          target={Math.max(total, 1)}
          figures={t('route.frames', { done, total })}
        />
      </div>
    {:else if phase === 'done' && result}
      <p class="saved" role="status" data-testid="route-export-saved">
        {t('route.saved', { filename: result.filename, directory: result.directory })}
      </p>
      <OpenFolder which="exports" testid="route-export-open-folder" />
    {:else if phase === 'failed'}
      <p class="failure" role="alert" data-testid="route-export-failure">{failure}</p>
    {/if}
  </div>
  <footer>
    {#if busy}
      <Button variant="secondary" disabled={phase === 'saving'} onclick={stop} data-testid="route-export-stop">
        {t('route.stop')}
      </Button>
    {:else}
      <Button variant="quiet" onclick={close} data-testid="route-export-close">{t('common.close')}</Button>
      <Button
        variant="primary"
        disabled={!track || method === null || (chosenKind === 'video' && method === 'none')}
        onclick={render}
        data-testid="route-export-render"
      >
        {chosenKind === 'image' ? t('route.renderImage') : t('route.renderVideo')}
      </Button>
    {/if}
  </footer>
</dialog>

<style>
  dialog {
    width: min(var(--dialog-max), calc(100vw - var(--space-8)));
    max-height: calc(100vh - var(--space-8));
    padding: var(--space-6);
    border: var(--border-width) solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--bg-raised);
    color: var(--text);
  }

  dialog::backdrop {
    background: var(--backdrop);
  }

  h2 {
    margin: 0 0 var(--space-4);
    font-size: var(--text-lg);
    font-weight: var(--weight-strong);
  }

  .body {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
    font-size: var(--text-sm);
    line-height: var(--leading-normal);
  }

  .holds {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }

  .holds p,
  .holds ul {
    margin: 0;
  }

  .holds ul {
    padding-left: var(--space-5);
  }

  .warning {
    font-weight: var(--weight-strong);
  }

  .choices {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-3);
  }

  .note {
    margin: 0;
    color: var(--text-muted);
  }

  .preview {
    display: block;
    align-self: center;
    height: 12rem;
    width: auto;
    max-width: 100%;
    border-radius: var(--radius);
  }

  .preview.wide {
    height: auto;
    width: 100%;
  }

  .saved {
    margin: 0;
    overflow-wrap: anywhere;
  }

  .failure {
    margin: 0;
    color: var(--danger);
  }

  footer {
    display: flex;
    justify-content: flex-end;
    gap: var(--space-2);
    margin-top: var(--space-6);
  }
</style>
