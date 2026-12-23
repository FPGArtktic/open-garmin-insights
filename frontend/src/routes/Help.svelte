<script lang="ts">
  /**
   * The user guide, inside the application.
   *
   * The chapters are the files in `docs/user`, copied into the build, so what is shown here is
   * the guide of the version that is installed and it opens with no network at all. `/help` is
   * the contents (`index.md`) and `/help/<chapter>` one chapter, in the interface's language.
   */
  import ErrorState from '../lib/components/ErrorState.svelte'
  import Icon from '../lib/components/Icon.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import { getLanguage, t } from '../lib/i18n/index.svelte'
  import { renderMarkdown } from '../lib/markdown'
  import { currentPath, link, navigate } from '../lib/router.svelte'

  const PREFIX = '/help/'
  const CHAPTER = /^[a-z0-9-]+$/

  const chapter = $derived(
    currentPath().startsWith(PREFIX) ? currentPath().slice(PREFIX.length) : 'index',
  )
  const language = $derived(getLanguage())

  let html = $state('')
  let failure = $state('')
  let loading = $state(true)
  let article = $state<HTMLElement | undefined>()

  $effect(() => {
    const name = chapter
    const lang = language
    failure = ''
    if (!CHAPTER.test(name)) {
      failure = 'not_found'
      loading = false
      return
    }
    loading = true
    let cancelled = false
    void (async () => {
      try {
        const response = await fetch(`/guide/${lang}/${name}.md`)
        if (!response.ok) {
          if (!cancelled) failure = response.status === 404 ? 'not_found' : 'request_failed'
          return
        }
        const text = await response.text()
        if (!cancelled) html = renderMarkdown(text)
      } catch {
        if (!cancelled) failure = 'unreachable'
      } finally {
        if (!cancelled) loading = false
      }
    })()
    return () => {
      cancelled = true
    }
  })

  /**
   * A link to a heading in another chapter lands on that heading. One frame later than the
   * shell's own focus on the screen's first heading, so this one is the one that stays.
   */
  $effect(() => {
    if (loading || failure || !article) return
    void html
    const id = decodeURIComponent(location.hash.slice(1))
    if (!id) return
    requestAnimationFrame(() => {
      const target = document.getElementById(id)
      if (!target) return
      target.tabIndex = -1
      target.focus()
      target.scrollIntoView()
    })
  })

  /**
   * The chapters' own links are written into the page as HTML, so `use:link` cannot reach them
   * one by one; this catches them where they bubble up instead. Only links into the application
   * are taken over: a link to a heading on this page is left to the browser, and a web address
   * opens in a new tab as the renderer wrote it.
   */
  function followLinks(node: HTMLElement): { destroy(): void } {
    function onClick(event: MouseEvent) {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey) return
      const anchor = (event.target as Element | null)?.closest('a')
      const href = anchor?.getAttribute('href')
      if (!href || !href.startsWith('/')) return
      event.preventDefault()
      navigate(href)
    }
    node.addEventListener('click', onClick)
    return {
      destroy() {
        node.removeEventListener('click', onClick)
      },
    }
  }
</script>

<div class="help" data-testid="help">
  {#if chapter !== 'index'}
    <a class="contents" href="/help" use:link data-testid="help-contents">
      <Icon name="chevron-left" size={16} />
      <span>{t('help.contents')}</span>
    </a>
  {/if}

  {#if loading}
    <LoadingState label={t('state.loading')} rows={6} />
  {:else if failure}
    <ErrorState
      title={t('state.errorTitle')}
      message={failure === 'not_found' ? t('help.notFound') : t(`error.${failure}`)}
    />
  {:else}
    <article class="guide" lang={language} use:followLinks bind:this={article} data-testid="help-chapter">
      <!-- eslint-disable-next-line svelte/no-at-html-tags -- the renderer escapes every piece of text before it marks it up, and the source is the guide shipped with this build -->
      {@html html}
    </article>
  {/if}
</div>

<style>
  .help {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }

  .contents {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    align-self: flex-start;
    color: var(--text-muted);
    font-size: var(--text-sm);
    text-decoration: none;
  }

  .contents:hover {
    color: var(--text);
  }

  .guide {
    max-width: var(--prose-max);
    padding: var(--space-6);
    border: var(--border-width) solid var(--border);
    border-radius: var(--radius);
    background: var(--bg-raised);
    color: var(--text);
    font-size: var(--text-md);
    line-height: var(--leading-normal);
  }

  .guide :global(h2) {
    margin: 0 0 var(--space-4);
    font-size: var(--text-lg);
    line-height: var(--leading-tight);
  }

  .guide :global(h3) {
    margin: var(--space-8) 0 var(--space-2);
    font-size: var(--text-md);
    line-height: var(--leading-tight);
  }

  .guide :global(h4),
  .guide :global(h5),
  .guide :global(h6) {
    margin: var(--space-6) 0 var(--space-2);
    font-size: var(--text-base);
  }

  .guide :global(p),
  .guide :global(ul),
  .guide :global(ol),
  .guide :global(blockquote),
  .guide :global(pre),
  .guide :global(.table) {
    margin: 0 0 var(--space-3);
  }

  .guide :global(ul),
  .guide :global(ol) {
    padding-left: var(--space-6);
  }

  .guide :global(li + li) {
    margin-top: var(--space-1);
  }

  .guide :global(.loose > li + li) {
    margin-top: var(--space-3);
  }

  .guide :global(li > ul),
  .guide :global(li > ol),
  .guide :global(li > p:last-child) {
    margin-bottom: 0;
  }

  .guide :global(li > ul),
  .guide :global(li > ol) {
    margin-top: var(--space-2);
  }

  .guide :global(blockquote) {
    padding: var(--space-2) var(--space-4);
    border-left: var(--border-width-thick) solid var(--border-strong);
    color: var(--text-muted);
  }

  .guide :global(blockquote > :last-child) {
    margin-bottom: 0;
  }

  .guide :global(code) {
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    overflow-wrap: anywhere;
  }

  .guide :global(pre) {
    padding: var(--space-3);
    border-radius: var(--radius);
    background: var(--bg-sunken);
    overflow-x: auto;
  }

  .guide :global(a) {
    color: var(--accent);
  }

  .guide :global(img) {
    display: block;
    max-width: 100%;
    height: auto;
    margin: var(--space-2) 0;
    border: var(--border-width) solid var(--border);
    border-radius: var(--radius);
  }

  .guide :global(.table) {
    overflow-x: auto;
  }

  .guide :global(table) {
    border-collapse: collapse;
    font-size: var(--text-base);
  }

  .guide :global(th),
  .guide :global(td) {
    padding: var(--space-2) var(--space-3);
    border-bottom: var(--border-width) solid var(--border);
    text-align: left;
    vertical-align: top;
  }

  .guide :global(th) {
    font-weight: var(--weight-strong);
  }

  .guide :global(:focus-visible) {
    outline-offset: var(--space-1);
  }
</style>
