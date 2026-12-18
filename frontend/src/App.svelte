<script lang="ts">
  import type { Component } from 'svelte'

  import AppShell from './lib/components/AppShell.svelte'
  import ErrorState from './lib/components/ErrorState.svelte'
  import LoadingState from './lib/components/LoadingState.svelte'
  import Button from './lib/components/Button.svelte'
  import { currentPath, navigate } from './lib/router.svelte'
  import { setLanguage, t, type Language } from './lib/i18n/index.svelte'
  import { setUnits, unitsChosen, type UnitSystem } from './lib/units.svelte'

  /**
   * Every screen is a lazily loaded route, so the first load carries only the shell. The chart
   * library will arrive with the screens that draw charts and nowhere else.
   */
  const routes: Record<string, () => Promise<{ default: Component }>> = {
    '/': () => import('./routes/Overview.svelte'),
    '/activities': () => import('./routes/Activities.svelte'),
    '/recovery': () => import('./routes/Recovery.svelte'),
    '/nutrition': () => import('./routes/Nutrition.svelte'),
    '/weight': () => import('./routes/Weight.svelte'),
    '/charts': () => import('./routes/Charts.svelte'),
    '/assistant': () => import('./routes/Assistant.svelte'),
    '/data': () => import('./routes/Data.svelte'),
    '/settings': () => import('./routes/Settings.svelte'),
    '/dev/components': () => import('./routes/Components.svelte'),
  }

  type Meta = { version: string; offline: boolean; language: Language; units: UnitSystem }

  let meta = $state<Meta>({ version: '', offline: false, language: 'en', units: 'metric' })

  // One request on start: version, mode and the language the backend resolved from the OS locale.
  $effect(() => {
    void (async () => {
      try {
        const response = await fetch('/api/meta')
        if (!response.ok) return
        const body = (await response.json()) as Meta
        meta = body
        // The backend's answer only wins when the person has not already chosen in this browser.
        if (typeof localStorage !== 'undefined' && !localStorage.getItem('ogi-language')) {
          setLanguage(body.language)
        }
        if (body.units && !unitsChosen()) setUnits(body.units)
      } catch {
        // The shell must render with no backend at all: a screenshot run serves static files only.
      }
    })()
  })

  const path = $derived(currentPath())
  // A screen that has its own detail view keeps one entry here: `/activities/<id>` resolves to the
  // Activities screen, which reads the path itself. That keeps the router at thirty lines.
  const routeKey = $derived(path.startsWith('/activities/') ? '/activities' : path)
  const loader = $derived(routes[routeKey])
</script>

<AppShell version={meta.version} offline={meta.offline}>
  {#if loader}
    {#key routeKey}
      {#await loader()}
        <LoadingState label={t('state.loading')} rows={4} />
      {:then module}
        {@const Screen = module.default}
        <Screen />
      {:catch}
        <ErrorState title={t('state.errorTitle')} message={t('error.error')} />
      {/await}
    {/key}
  {:else}
    <ErrorState title={t('state.errorTitle')} message={t('error.not_found')}>
      {#snippet action()}
        <Button variant="secondary" onclick={() => navigate('/')}>{t('nav.overview')}</Button>
      {/snippet}
    </ErrorState>
  {/if}
</AppShell>
