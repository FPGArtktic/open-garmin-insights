<script lang="ts">
  /**
   * The route, drawn from the recorded positions: over OpenStreetMap tiles online, on a plain
   * background offline (ADR 0007, ADR 0027).
   *
   * The server has already taken out every point within the privacy radius of the start or the
   * finish, so nothing here can show the front door: what is not sent cannot be drawn. A stretch
   * hidden in the middle of the run breaks the line instead of being bridged.
   *
   * Online, `RouteTileMap` draws the same points over tiles, and is fetched only then, so Leaflet
   * weighs on nothing offline. Offline -- or if that file cannot be loaded -- the plain drawing
   * below is the map: projected in Web Mercator, the projection the tiles use, north up, one
   * unit of x one unit of y, so the shape is never stretched to fill the box. Tile controls are
   * not hidden offline so much as never there.
   */
  import type { Component } from 'svelte'
  import { getMeta, getRoute, type RouteAnswer } from '../lib/api'
  import Button from '../lib/components/Button.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import { t } from '../lib/i18n/index.svelte'
  import { link } from '../lib/router.svelte'
  import { formatDistance } from '../lib/units.svelte'

  /** `colour` is a CSS value, a `var(--sport-...)` token: it goes in `style`, where `var()` works. */
  let {
    activityId,
    colour,
    sport,
    subSport,
    localDate,
  }: {
    activityId: string
    colour: string
    sport: string
    subSport: string | null
    localDate: string
  } = $props()

  /**
   * The export dialog, fetched the first time it is asked for: the renderer, the encoder and the
   * MP4 writer are a chunk of their own and never weigh on the activity screen (ADR 0028).
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- a lazily loaded component's props
  let ExportDialog = $state<Component<any> | null>(null)
  let exporting = $state(false)

  async function openExport() {
    if (!ExportDialog) ExportDialog = (await import('./RouteExportDialog.svelte')).default
    exporting = true
  }

  /** The drawing's own coordinate space; the SVG scales it to the panel. */
  const WIDTH = 640
  const HEIGHT = 400
  const MARGIN = 24

  let answer = $state<RouteAnswer | null>(null)
  let failure = $state<string | null>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- a lazily loaded component's props
  let TileMap = $state<Component<any> | null>(null)

  /**
   * The tile map's code, online only. Offline mode is read first and a failure to read it counts
   * as offline: the safe mistake is a map without tiles, never a request that should not leave.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- a lazily loaded component's props
  async function tileMapIfOnline(): Promise<Component<any> | null> {
    try {
      if ((await getMeta()).offline) return null
      return (await import('./RouteTileMap.svelte')).default
    } catch {
      return null
    }
  }

  $effect(() => {
    const wanted = activityId
    let cancelled = false
    void (async () => {
      answer = null
      failure = null
      try {
        const [loaded, map] = await Promise.all([getRoute(wanted), tileMapIfOnline()])
        if (!cancelled) {
          TileMap = map
          answer = loaded
        }
      } catch (error) {
        if (!cancelled) failure = error instanceof Error ? error.message : 'error'
      }
    })()
    return () => {
      cancelled = true
    }
  })

  /** Web Mercator, on the unit square: x grows east, y grows south. */
  function project(latitude: number, longitude: number): [number, number] {
    const phi = (latitude * Math.PI) / 180
    return [(longitude + 180) / 360, (1 - Math.log(Math.tan(phi) + 1 / Math.cos(phi)) / Math.PI) / 2]
  }

  /** One SVG path per unbroken stretch, fitted into the drawing with one scale for both axes. */
  const lines = $derived.by(() => {
    if (!answer) return []
    const track = answer.track
    // The lists are parallel by contract; a point missing a partner is dropped, not invented.
    const rows = track.latitude_deg.flatMap((latitude, i) => {
      const longitude = track.longitude_deg[i]
      const part = track.segment[i]
      return longitude === undefined || part === undefined ? [] : [{ latitude, longitude, part }]
    })
    const first = rows[0]
    if (!first) return []
    const points = rows.map((row) => project(row.latitude, row.longitude))
    const xs = points.map(([x]) => x)
    const ys = points.map(([, y]) => y)
    const minX = Math.min(...xs)
    const minY = Math.min(...ys)
    const spanX = Math.max(...xs) - minX
    const spanY = Math.max(...ys) - minY
    const fit = [
      spanX > 0 ? (WIDTH - 2 * MARGIN) / spanX : Infinity,
      spanY > 0 ? (HEIGHT - 2 * MARGIN) / spanY : Infinity,
    ]
    const scale = Number.isFinite(Math.min(...fit)) ? Math.min(...fit) : 1
    const left = (WIDTH - spanX * scale) / 2
    const top = (HEIGHT - spanY * scale) / 2
    const stretches: { key: number; path: string; dot: [number, number] | null }[] = []
    let current: [number, number][] = []
    let segment = first.part
    const close = () => {
      const [start] = current
      if (!start) return
      const path = current
        .map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${x.toFixed(1)} ${y.toFixed(1)}`)
        .join(' ')
      stretches.push({ key: segment, path, dot: current.length === 1 ? start : null })
      current = []
    }
    points.forEach(([x, y], i) => {
      const part = rows[i]?.part ?? segment
      if (part !== segment) {
        close()
        segment = part
      }
      current.push([left + (x - minX) * scale, top + (y - minY) * scale])
    })
    close()
    return stretches
  })

  const radius = $derived(answer ? formatDistance(answer.privacy_radius_m) : null)
  const allHidden = $derived(
    answer !== null && answer.positioned_records > 0 && answer.track.latitude_deg.length === 0,
  )
</script>

{#if failure}
  <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
{:else if !answer}
  <LoadingState label={t('state.loading')} rows={3} />
{:else if answer.positioned_records > 0}
  <Panel title={t('route.title')} testid="route-panel">
    <!-- All hidden says the radius itself, so the note below it would only repeat it. -->
    {#if allHidden}
      <p class="note" data-testid="route-all-hidden">
        {t('route.allHidden', { distance: `${radius?.value} ${radius?.unit}` })}
        <a href="/settings" use:link>{t('route.change')}</a>
      </p>
    {:else if TileMap}
      <TileMap {answer} {colour} label={t('route.label', { count: lines.length })} />
    {:else}
      <svg
        class="map"
        viewBox="0 0 {WIDTH} {HEIGHT}"
        role="img"
        aria-label={t('route.label', { count: lines.length })}
        data-testid="route-map"
        data-map="plain"
      >
        {#each lines as line (line.key)}
          {#if line.dot}
            <circle
              cx={line.dot[0]}
              cy={line.dot[1]}
              r="3"
              style:fill={colour}
              data-testid="route-line"
            />
          {:else}
            <path
              d={line.path}
              style:stroke={colour}
              fill="none"
              stroke-linejoin="round"
              stroke-linecap="round"
              vector-effect="non-scaling-stroke"
              data-testid="route-line"
            />
          {/if}
        {/each}
      </svg>
    {/if}
    {#if !allHidden}
      {#if answer.privacy_radius_m > 0}
        <p class="note" data-testid="route-privacy">
          {t('route.hidden', { distance: `${radius?.value} ${radius?.unit}` })}
          <a href="/settings" use:link>{t('route.change')}</a>
        </p>
      {:else}
        <p class="note warning" data-testid="route-privacy">
          {t('route.everything')}
          <a href="/settings" use:link>{t('route.change')}</a>
        </p>
      {/if}
      <div class="actions">
        <Button onclick={openExport} data-testid="route-export-open">{t('route.export')}</Button>
      </div>
      {#if ExportDialog}
        <ExportDialog
          bind:open={exporting}
          {activityId}
          {answer}
          {colour}
          {sport}
          {subSport}
          {localDate}
        />
      {/if}
    {/if}
  </Panel>
{/if}

<style>
  .map {
    display: block;
    width: 100%;
    max-height: 26rem;
    background: var(--bg-sunken);
    border-radius: var(--radius);
  }

  .map path {
    stroke-width: var(--border-width-thick);
  }

  .note {
    margin: var(--space-3) 0 0;
    max-width: 72ch;
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .warning {
    color: var(--text);
  }

  .actions {
    margin-top: var(--space-3);
  }
</style>
