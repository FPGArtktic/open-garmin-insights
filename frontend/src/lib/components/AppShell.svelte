<script lang="ts">
  import type { Snippet } from 'svelte'
  import { currentPath, link, navigate } from '../router.svelte'
  import { t } from '../i18n/index.svelte'
  import { ApiError, quitApplication } from '../api'
  import Badge from './Badge.svelte'
  import ConfirmDialog from './ConfirmDialog.svelte'
  import Icon from './Icon.svelte'
  import type { IconName } from './icon-names'
  import LanguageSelect from './LanguageSelect.svelte'
  import UnitSelect from './UnitSelect.svelte'
  import ThemeToggle from './ThemeToggle.svelte'

  let {
    version = '',
    offline = false,
    children,
  }: { version?: string; offline?: boolean; children: Snippet } = $props()

  /**
   * Where focus goes after a navigation.
   *
   * Clicking a row destroys the table the link lived in, so the element that had focus stops
   * existing and the browser drops focus on `<body>`. A keyboard user is then back at the top of
   * the document with nothing announced, which fails the keyboard rule the rest of the interface
   * is held to. So the main region takes focus instead.
   *
   * Focus lands on the new screen's **first heading**, not on the region itself. Both were
   * measured: after a keyboard navigation the region does match `:focus-visible`, and the one
   * focus style in `tokens.css` then draws a 2 px outline around the whole content area, which
   * reads as a rendering fault rather than as an indicator. A heading takes the same outline and
   * looks deliberate, and a screen reader announces the title of what was opened rather than the
   * whole region. The region is the fallback for a screen that has no heading at all.
   *
   * `tabindex="-1"` makes a target focusable programmatically **without** putting it in the tab
   * order. The focus style is never removed, only aimed at something worth outlining.
   */
  let main = $state<HTMLElement | undefined>()
  let navigated = false

  /** Focus the new screen's first heading. Answers whether there was one yet. */
  function focusHeading(): boolean {
    const heading = main?.querySelector<HTMLElement>('h1, h2')
    if (!heading) return false
    heading.tabIndex = -1
    heading.focus()
    return true
  }

  /** The fallback, and the only caller allowed to outline the whole content area. */
  function focusRegion() {
    main?.focus()
  }

  $effect(() => {
    const here = currentPath()
    // The first render is the page loading, not a navigation: focus belongs at the top of the
    // document, where the browser already put it, not past the navigation.
    if (!navigated) {
      navigated = true
      return
    }
    void here
    // A screen is loaded lazily and then fetches, so its heading is not in the document on the
    // frame the path changes - measured: one `requestAnimationFrame` always found the fallback.
    // So wait for it, briefly and with a bound, and give up to the region rather than hang.
    let frames = 0
    let cancelled = false
    // What had focus when the path changed: a nav link, or the body once the clicked row is gone.
    const before = typeof document === 'undefined' ? null : document.activeElement
    const settle = () => {
      if (cancelled || !main) return
      // Somebody has already chosen where focus goes on the new screen: the person clicked into a
      // field the moment it appeared, or the screen focused something itself. Taking it to the
      // heading now would send what they type nowhere. Found in Firefox on 2026-12-23, where the
      // heading and the assistant's question field appear in one frame and the next frame took
      // focus out of the field mid-sentence.
      const active = document.activeElement
      if (active && active !== before && active !== main && main.contains(active)) return
      if (focusHeading()) return
      // About half a second at 60 Hz. Past that the screen is slow or genuinely has no heading,
      // and leaving focus on the body is worse than outlining the region. It does not try again
      // afterwards: if the focus test ever flakes on a slow runner, this is why.
      if (frames++ > 30) {
        focusRegion()
        return
      }
      requestAnimationFrame(settle)
    }
    requestAnimationFrame(settle)
    return () => {
      cancelled = true
    }
  })

  /**
   * Quit. The Windows executable runs without a console window, so this is the only ordinary way
   * to stop it; under `uvx` it saves finding the terminal. Once the server has said it is
   * stopping, nothing on the page can work any more, so the whole shell is replaced by a page
   * that says so -- the alternative is every screen failing one request at a time.
   */
  let quitOpen = $state(false)
  let quitButton = $state<HTMLButtonElement | null>(null)
  /*
   * The dialog exists only while it is open. Mounted all the time, its closed `<h2>` sat in the
   * DOM of every screen, ahead of the screen's own headings, and a locator for "the first heading"
   * found it: twenty interface tests failed on it. Unmounting an open dialog skips the browser's
   * own return of focus, so it is given back to the Quit button here.
   */
  let quitWasOpen = false
  $effect(() => {
    if (quitOpen) {
      quitWasOpen = true
      return
    }
    if (quitWasOpen && !stopped) {
      quitWasOpen = false
      quitButton?.focus()
    }
  })
  let quitting = $state(false)
  let quitFailure = $state('')
  let stopped = $state(false)

  async function quit() {
    quitting = true
    quitFailure = ''
    try {
      await quitApplication()
      quitOpen = false
      stopped = true
    } catch (error) {
      quitFailure = error instanceof ApiError ? error.code : 'request_failed'
    } finally {
      quitting = false
    }
  }

  type Item = { path: string; key: string; icon: IconName }

  // Order follows the daily loop: what happened, how the body is, what was eaten, then tools.
  const items: Item[] = [
    { path: '/', key: 'overview', icon: 'overview' },
    { path: '/activities', key: 'activities', icon: 'activities' },
    { path: '/recovery', key: 'recovery', icon: 'recovery' },
    { path: '/nutrition', key: 'nutrition', icon: 'nutrition' },
    { path: '/fasting', key: 'fasting', icon: 'fasting' },
    { path: '/weight', key: 'weight', icon: 'weight' },
    { path: '/charts', key: 'charts', icon: 'charts' },
    { path: '/assistant', key: 'assistant', icon: 'assistant' },
    { path: '/data', key: 'data', icon: 'data' },
    { path: '/settings', key: 'settings', icon: 'settings' },
    { path: '/help', key: 'help', icon: 'help' },
  ]

  const path = $derived(currentPath())

  /**
   * The section a path belongs to. `/activities/<id>` is still the Activities section, so both
   * the heading and the highlighted link say so rather than falling back to the Overview.
   */
  function sectionOf(current: string): Item | undefined {
    return items.find(
      (item) =>
        item.path === current || (item.path !== '/' && current.startsWith(`${item.path}/`)),
    )
  }

  const section = $derived(sectionOf(path))
  const title = $derived(
    t(`nav.${section?.key ?? (path.startsWith('/dev') ? 'components' : 'overview')}`),
  )
</script>

{#if stopped}
  <main class="stopped" data-testid="app-stopped">
    <h1>{t('quit.stoppedTitle')}</h1>
    <p>{t('quit.stoppedBody')}</p>
  </main>
{:else}
<div class="shell">
  <!--
    The way past the navigation. Ten items stand between the top of the document and the
    content, and a keyboard user tabs through all of them on arrival at every screen.

    A button rather than `<a href="#main">`: an anchor would push a history entry, and the Back
    button would then undo the skip instead of leaving the screen, which is exactly the fault
    `leaveFor()` exists to avoid.

    It lands on the same target a navigation does - the heading, not the region. A skip link is
    only ever activated by keyboard, so sending it to the region would draw the whole-content
    outline on every single use, which is the one case where it is certain to be wrong.
  -->
  <button
    class="skip"
    type="button"
    onclick={() => {
      if (!focusHeading()) focusRegion()
    }}>{t('nav.skip')}</button
  >

  <nav aria-label={t('nav.label')} data-testid="main-nav">
    <button class="brand" type="button" onclick={() => navigate('/')}>
      <span class="mark" aria-hidden="true"></span>
      <span class="brand-text">{t('app.name')}</span>
    </button>

    <ul>
      {#each items as item (item.path)}
        <li>
          <a
            href={item.path}
            use:link
            class:active={section?.path === item.path}
            aria-current={section?.path === item.path ? 'page' : undefined}
            aria-label={t(`nav.${item.key}`)}
          >
            <Icon name={item.icon} size={16} />
            <span>{t(`nav.${item.key}`)}</span>
          </a>
        </li>
      {/each}
    </ul>

    <!--
      Every item carries its name as `aria-label` as well as in its text. Below 900 px the text
      is `display: none` and the icon is decorative, so without it each link and the Quit button
      would reach a screen reader with no name at all.
    -->
    <a
      href="/dev/components"
      use:link
      class="dev"
      class:active={path === '/dev/components'}
      aria-label={t('nav.components')}
    >
      <Icon name="components" size={16} />
      <span>{t('nav.components')}</span>
    </a>
    <button
      bind:this={quitButton}
      class="quit"
      type="button"
      aria-label={t('quit.button')}
      data-testid="quit"
      onclick={() => {
        quitFailure = ''
        quitOpen = true
      }}
    >
      <Icon name="power" size={16} />
      <span>{t('quit.button')}</span>
    </button>
  </nav>

  {#if quitOpen}
    <ConfirmDialog
      bind:open={quitOpen}
      title={t('quit.title')}
      confirmLabel={t('quit.confirm')}
      confirmVariant="primary"
      busy={quitting}
      onconfirm={quit}
      testid="quit-dialog"
    >
      <p>{t('quit.body')}</p>
      {#if quitFailure}
        <p class="quit-failure" role="alert">{t(`error.${quitFailure}`)}</p>
      {/if}
    </ConfirmDialog>
  {/if}

  <div class="main">
    <header>
      <h1>{title}</h1>
      <div class="controls">
        {#if offline}
          <Badge tone="warning">{t('app.offlineBadge')}</Badge>
        {/if}
        <UnitSelect />
        <LanguageSelect />
        <ThemeToggle />
      </div>
    </header>

    <main bind:this={main} tabindex="-1">
      <div class="content">
        {@render children()}
      </div>
    </main>

    <footer>
      <span>{t('app.name')}{#if version}&nbsp;<span class="num">{version}</span>{/if}</span>
      <span class="dot" aria-hidden="true">·</span>
      <a href="https://github.com/FPGArtktic" target="_blank" rel="noreferrer noopener"
        >Mateusz Okulanis</a
      >
      <span class="dot" aria-hidden="true">·</span>
      <span class="disclaimer">{t('app.notAffiliated')}</span>
    </footer>
  </div>
</div>
{/if}

<style>
  .shell {
    display: grid;
    grid-template-columns: var(--nav-width) 1fr;
    min-height: 100vh;
  }

  nav {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
    padding: var(--space-3);
    border-right: var(--border-width) solid var(--border);
    background: var(--bg-sunken);
  }

  .brand {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-2);
    margin-bottom: var(--space-3);
    border: none;
    background: none;
    color: var(--text);
    font-family: inherit;
    font-size: var(--text-base);
    font-weight: var(--weight-strong);
    text-align: left;
    cursor: pointer;
  }

  .mark {
    flex: none;
    width: 14px;
    height: 14px;
    border: 2px solid var(--accent);
    border-radius: var(--radius-full);
    border-right-color: transparent;
    transform: rotate(-45deg);
  }

  .brand-text {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  ul {
    display: flex;
    flex-direction: column;
    gap: 2px;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  nav a {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-2);
    border-radius: var(--radius);
    color: var(--text-muted);
    font-size: var(--text-base);
    text-decoration: none;
  }

  nav a:hover {
    background: var(--bg-hover);
    color: var(--text);
  }

  nav a.active {
    background: var(--accent-subtle);
    color: var(--accent);
    font-weight: var(--weight-strong);
  }

  .dev {
    margin-top: auto;
    border-top: var(--border-width) solid var(--border);
    padding-top: var(--space-3) !important;
    font-size: var(--text-sm) !important;
  }

  .quit {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-2);
    border: none;
    border-radius: var(--radius);
    background: none;
    color: var(--text-muted);
    font-family: inherit;
    font-size: var(--text-sm);
    text-align: left;
    cursor: pointer;
  }

  .quit:hover {
    background: var(--bg-hover);
    color: var(--text);
  }

  .quit-failure {
    color: var(--danger);
  }

  .stopped {
    max-width: var(--dialog-max);
    margin: var(--space-12) auto;
    padding: 0 var(--space-6);
  }

  .stopped h1 {
    margin: 0 0 var(--space-3);
    font-size: var(--text-xl);
  }

  .stopped p {
    color: var(--text-muted);
  }

  /* Off the canvas until it is focused, so it costs a mouse user nothing and a keyboard user
     finds it first. Not `display: none` and not `visibility: hidden`: either would take it out
     of the tab order, which is the one thing it is for. */
  .skip {
    /* `fixed`, not `absolute`: absolute resolves against the document here, so on a screen the
       user had scrolled the link would sit near the top of the *document*, off screen. */
    position: fixed;
    left: var(--space-2);
    top: var(--space-2);
    z-index: var(--z-skip-link);
    padding: var(--space-2) var(--space-3);
    background: var(--bg-raised);
    color: var(--text);
    border: var(--border-width) solid var(--border-strong);
    border-radius: var(--radius);
    font-size: var(--text-sm);
    cursor: pointer;
    /* Moved with `transform`, not with `top`: the performance budget allows opacity and
       transform only, because those are the two a browser can animate without laying out the
       page again. Off the canvas by its own height plus the gap it would leave. */
    transform: translateY(calc(-100% - var(--space-4)));
    transition: transform var(--duration) var(--easing);
  }

  .skip:focus {
    transform: translateY(0);
  }

  .main {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }

  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-4);
    padding: var(--space-3) var(--space-6);
    border-bottom: var(--border-width) solid var(--border);
    background: var(--bg-raised);
  }

  .controls {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }

  main {
    flex: 1;
    padding: var(--space-6);
  }

  .content {
    max-width: var(--content-max);
  }

  footer {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-3) var(--space-6);
    border-top: var(--border-width) solid var(--border);
    color: var(--text-subtle);
    font-size: var(--text-xs);
  }

  footer a {
    color: var(--text-muted);
  }

  .dot {
    color: var(--border-strong);
  }

  .disclaimer {
    flex: 1 1 auto;
    min-width: 0;
  }

  /* Below 900 px the navigation becomes a row across the top. */
  @media (max-width: 900px) {
    .shell {
      grid-template-columns: 1fr;
    }

    nav {
      flex-direction: row;
      align-items: center;
      gap: var(--space-2);
      overflow-x: auto;
      border-right: none;
      border-bottom: var(--border-width) solid var(--border);
    }

    .brand {
      margin-bottom: 0;
    }

    .brand-text {
      display: none;
    }

    ul {
      flex-direction: row;
    }

    nav a span,
    .quit span {
      display: none;
    }

    .dev {
      margin-top: 0;
      border-top: none;
      padding-top: var(--space-2) !important;
    }

    header,
    main,
    footer {
      padding-left: var(--space-4);
      padding-right: var(--space-4);
    }
  }
</style>
