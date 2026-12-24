<script lang="ts">
  /**
   * The route over OpenStreetMap tiles, online only (ADR 0007).
   *
   * Loaded on its own, the first time an online activity screen draws a route, so Leaflet weighs
   * on nothing else; offline, `RouteMap` keeps its plain drawing and this file is never fetched.
   *
   * Every tile is asked of this application at `/api/tiles/...`, never of the tile server: the
   * server fetches the one tile through `http.py`, keeps it on disk and refuses offline. Leaflet
   * asks only for the tiles in view, which is all the tile policy allows; nothing here preloads
   * a neighbour or another zoom level.
   *
   * The track is drawn as vector lines over the tiles, one per unbroken stretch, from the same
   * points the plain drawing uses, so a tile that fails leaves a grey square under a whole route
   * and never a hole in it. What the server left out within the privacy radius is not here to
   * draw.
   */
  import * as L from 'leaflet'
  import leafletStyles from 'leaflet/dist/leaflet.css?raw'
  import { onMount } from 'svelte'
  import type { RouteAnswer } from '../lib/api'
  import { t } from '../lib/i18n/index.svelte'

  let {
    answer,
    colour,
    label,
  }: {
    answer: RouteAnswer
    colour: string
    label: string
  } = $props()

  /** Far enough to walk round the route, not across the world. */
  const ROOM_AROUND = 1
  /** How far out from the fitted view a person may zoom. */
  const ZOOM_OUT_STEPS = 2
  /** Leaflet's own pan lasts 250 ms; the interface allows 150 (Performance budget). */
  const PAN_SECONDS = 0.15

  let container: HTMLDivElement

  /** Characters that would make the attribution's HTML say something else. */
  function escape(text: string): string {
    return text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)
  }

  /** The stretches as Leaflet wants them: lists of [lat, lon], split where `segment` changes. */
  function stretches(answer: RouteAnswer): L.LatLngTuple[][] {
    const track = answer.track
    const out: L.LatLngTuple[][] = []
    let current: L.LatLngTuple[] = []
    let segment: number | undefined
    track.latitude_deg.forEach((latitude, i) => {
      const longitude = track.longitude_deg[i]
      const part = track.segment[i]
      if (longitude === undefined || part === undefined) return
      if (segment !== undefined && part !== segment && current.length) {
        out.push(current)
        current = []
      }
      segment = part
      current.push([latitude, longitude])
    })
    if (current.length) out.push(current)
    return out
  }

  /**
   * Leaflet's own stylesheet, added the first time a tile map is drawn. The build puts every
   * stylesheet into one file loaded with the first screen, so a plain import would make every
   * screen, offline ones included, pay for a map most never show; carried in this file instead,
   * it arrives only with the map. Taken as it is written (`?raw`): its few `url(images/...)` rules
   * style the default marker and the layer switcher, neither of which this map uses, so they are
   * never fetched, and inlining their pictures would only make the file heavier.
   */
  function addLeafletStyles(): void {
    if (document.head.querySelector('style[data-styles="leaflet"]')) return
    const style = document.createElement('style')
    style.dataset.styles = 'leaflet'
    style.textContent = leafletStyles
    document.head.prepend(style)
  }

  /** The credit the licence asks for, in the active language, linked to its terms. */
  function credit(): string {
    return (
      `<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer"` +
      ` data-testid="route-attribution">${escape(t('route.attribution'))}</a>`
    )
  }

  let map = $state<L.Map | null>(null)

  onMount(() => {
    addLeafletStyles()
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const made = L.map(container, {
      zoomControl: false,
      attributionControl: true,
      // Leaflet's zoom and fade last 250 and 200 ms; the interface allows 150. Off, a zoom is a
      // jump and a tile simply appears, which is also what reduced motion asks for.
      zoomAnimation: false,
      fadeAnimation: false,
      markerZoomAnimation: false,
      inertia: !reduced,
      maxBoundsViscosity: 1,
    })
    // Keyboard and button pans go through `panBy`; this keeps them inside the 150 ms rule, and
    // still when reduced motion is asked for.
    const panBy = made.panBy.bind(made)
    made.panBy = (offset, options) =>
      panBy(offset, reduced ? { ...options, animate: false } : { duration: PAN_SECONDS, ...options })

    // The view first: Leaflet holds back every layer added to a map that has no view yet, so a
    // line added before it would not exist when its test id is set.
    const box = answer.bounds
    if (box) {
      const bounds = L.latLngBounds([box.south_deg, box.west_deg], [box.north_deg, box.east_deg])
      made.fitBounds(bounds, { padding: [24, 24], animate: false })
      made.setMinZoom(Math.max(0, made.getZoom() - ZOOM_OUT_STEPS))
      made.setMaxBounds(bounds.pad(ROOM_AROUND))
    } else {
      made.setView([0, 0], 2)
    }

    // Leaflet's own credit carries a flag icon; the licence asks only for OpenStreetMap's.
    made.attributionControl.setPrefix(false)
    L.tileLayer('/api/tiles/{z}/{x}/{y}.png', {
      maxZoom: 19,
      // A tile that fails stays empty and grey rather than showing a broken-image icon.
      errorTileUrl: 'data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==',
    }).addTo(made)

    const lines = stretches(answer)
    // A casing in the page's own background under every line first, so the sport's colour reads
    // against whatever the map draws beneath it -- a light map in the dark theme above all.
    for (const points of lines) {
      if (points.length > 1) {
        L.polyline(points, { className: 'ogi-route-casing', interactive: false }).addTo(made)
      }
    }
    for (const points of lines) {
      const layer =
        points.length === 1 && points[0]
          ? L.circleMarker(points[0], { radius: 3, className: 'ogi-route-dot', interactive: false })
          : L.polyline(points, { className: 'ogi-route-line', interactive: false })
      layer.addTo(made)
      layer.getElement()?.setAttribute('data-testid', 'route-line')
    }

    map = made
    return () => {
      map = null
      made.remove()
    }
  })

  // The words on the map follow the language, which can change while the map is open: the zoom
  // buttons are made afresh and the credit swapped, both through Leaflet's own API.
  $effect(() => {
    const current = map
    if (!current) return
    const zoom = L.control
      .zoom({ position: 'topleft', zoomInTitle: t('route.zoomIn'), zoomOutTitle: t('route.zoomOut') })
      .addTo(current)
    const words = credit()
    current.attributionControl.addAttribution(words)
    return () => {
      zoom.remove()
      current.attributionControl.removeAttribution(words)
    }
  })
</script>

<div
  bind:this={container}
  class="tiles"
  style:--route-colour={colour}
  role="region"
  aria-label={label}
  data-testid="route-map"
  data-map="tiles"
></div>

<style>
  .tiles {
    display: block;
    width: 100%;
    height: 26rem;
    background: var(--bg-sunken);
    border-radius: var(--radius);
    font-family: var(--font-sans);
    font-size: var(--text-xs);
  }

  .tiles :global(.ogi-route-line) {
    stroke: var(--route-colour);
    stroke-width: var(--border-width-thick);
    stroke-linecap: round;
    stroke-linejoin: round;
    fill: none;
  }

  .tiles :global(.ogi-route-casing) {
    stroke: var(--bg);
    stroke-width: calc(var(--border-width-thick) + var(--space-1));
    stroke-linecap: round;
    stroke-linejoin: round;
    fill: none;
  }

  .tiles :global(.ogi-route-dot) {
    stroke: none;
    fill: var(--route-colour);
    fill-opacity: 1;
  }

  .tiles :global(.leaflet-control-attribution) {
    background: var(--bg);
    color: var(--text);
    padding: 0 var(--space-1);
  }

  .tiles :global(.leaflet-control-attribution a) {
    color: var(--text);
  }

  .tiles :global(.leaflet-bar a) {
    background: var(--bg);
    color: var(--text);
    border-color: var(--border);
  }
</style>
