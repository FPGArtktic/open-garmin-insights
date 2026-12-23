<script lang="ts">
  /** The activities table: one row per session, newest first, filtered by sport. */
  import { listActivities, listSports, type ActivityPage, type SportCount } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import DataTable, { type Column, type Row } from '../lib/components/DataTable.svelte'
  import EmptyState from '../lib/components/EmptyState.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import { formatDate, formatDuration, formatNumber, t } from '../lib/i18n/index.svelte'
  import {
    formatDistance,
    formatElevation,
    formatPace,
    formatSpeed,
    formatSwimPace,
    recorded,
  } from '../lib/units.svelte'
  import { link } from '../lib/router.svelte'
  import { measureOf, sportLabel } from '../lib/sport'

  const PAGE_SIZE = 50

  let sport = $state('')
  let offset = $state(0)
  let sports = $state<SportCount[] | null>(null)
  let page = $state<ActivityPage | null>(null)
  let failure = $state<string | null>(null)

  // Changing the filter starts again at the first page: page 3 of running is not page 3 of
  // everything, and silently keeping the offset would show an empty table.
  //
  // **This effect must stay above the fetching one.** Both react to `sport`, and effects run in
  // the order they were created, so this one clears the offset before the other reads it. Swap
  // them and changing the sport from page two sends two requests - `offset=50` for the new sport,
  // then `offset=0` - and throws the first answer away. Measured, not reasoned about: the
  // interface suite counts the requests and fails on two.
  $effect(() => {
    void sport
    offset = 0
  })

  $effect(() => {
    const chosen = sport
    const from = offset
    let cancelled = false
    void (async () => {
      failure = null
      page = null
      try {
        const [loadedSports, loadedPage] = await Promise.all([
          sports ? Promise.resolve(sports) : listSports(),
          listActivities({ limit: PAGE_SIZE, offset: from, sport: chosen || undefined }),
        ])
        if (cancelled) return
        sports = loadedSports
        page = loadedPage
      } catch (error) {
        if (!cancelled) failure = error instanceof Error ? error.message : 'error'
      }
    })()
    return () => {
      cancelled = true
    }
  })

  // $derived, not a plain const: the language can be changed without reloading, and a heading
  // evaluated once at mount would stay in whichever language the screen opened in.
  const columns = $derived<Column[]>([
    { key: 'date', label: t('activity.date'), width: '7.5rem' },
    { key: 'sport', label: t('activity.sport'), width: '8rem' },
    { key: 'name', label: t('activity.name'), link: true },
    { key: 'type', label: t('sessionType.column'), width: '8rem' },
    { key: 'distance', label: t('activity.distance'), numeric: true, width: '7rem' },
    { key: 'duration', label: t('activity.movingTime'), numeric: true, width: '6.5rem' },
    {
      key: 'rate',
      label: t('activity.paceOrSpeed'),
      numeric: true,
      width: '7rem',
      wrapHeading: true,
    },
    {
      key: 'hr',
      label: t('activity.avgHeartRate'),
      numeric: true,
      width: '6rem',
      wrapHeading: true,
    },
    {
      key: 'ascent',
      label: t('activity.elevationGain'),
      numeric: true,
      width: '6rem',
      wrapHeading: true,
    },
  ])

  const rows = $derived<Row[]>(
    (page?.items ?? []).map((item) => {
      // `recorded` because a watch writes 0.0, not an empty field, for an activity that covered
      // no ground: an indoor session would otherwise read as nought metres at nought km/h.
      const metres = recorded(item.distance_m)
      const distance = metres == null ? null : formatDistance(metres)
      const speed = recorded(item.avg_speed_mps)
      // Three cases, not two: a swim is read per 100 m, which is neither a pace nor a speed.
      const measure = measureOf(item.sport)
      const rate =
        speed == null
          ? null
          : measure === 'swimPace'
            ? formatSwimPace(speed)
            : measure === 'pace'
              ? formatPace(speed)
              : formatSpeed(speed)
      const ascent =
        item.elevation_gain_m == null ? null : formatElevation(item.elevation_gain_m)
      return {
        href: `/activities/${encodeURIComponent(item.activity_id)}`,
        date: formatDate(item.local_date),
        sport: sportLabel(item.sport, item.sub_sport),
        name: item.name?.trim() || sportLabel(item.sport, item.sub_sport),
        // Empty for a sport the rules do not type: a walk has no type, which is not the same as
        // a run whose type is "unclassified".
        type: item.session_type
          ? item.session_type_overridden
            ? t('sessionType.cellYours', { type: t(`sessionType.types.${item.session_type}`) })
            : t(`sessionType.types.${item.session_type}`)
          : '',
        distance: distance ? `${distance.value} ${distance.unit}` : '–',
        duration: formatDuration(item.moving_duration_s ?? item.duration_s ?? 0),
        rate: rate ? `${rate.value} ${rate.unit}` : '–',
        hr: item.avg_hr_bpm == null ? '–' : `${formatNumber(item.avg_hr_bpm)} ${t('units.bpm')}`,
        ascent: ascent ? `${ascent.value} ${ascent.unit}` : '–',
      }
    }),
  )

  const options = $derived([
    { value: '', label: t('activity.all') },
    ...(sports ?? []).map((entry) => ({
      value: entry.sport,
      label: `${sportLabel(entry.sport)} (${entry.activities})`,
    })),
  ])
</script>

<Panel title={t('activity.title')}>
  {#snippet actions()}
    {#if page}
      <Badge>{t('activity.count', { count: page.total })}</Badge>
    {/if}
  {/snippet}

  <div class="filter">
    <SelectField label={t('activity.sport')} bind:value={sport} {options} />
    <a class="to-progress" href="/activities/progress" use:link data-testid="open-progress">
      {t('progress.open')}
    </a>
  </div>

  {#if failure}
    <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
  {:else if !page}
    <LoadingState label={t('state.loading')} rows={6} />
  {:else}
    <DataTable {columns} {rows} caption={t('activity.title')}>
      {#snippet empty()}
        <EmptyState title={t('state.emptyTitle')} body={t('activity.emptyMessage')} />
      {/snippet}
    </DataTable>

    {#if page.total > PAGE_SIZE}
      <nav class="pager" aria-label={t('activity.pagination')}>
        <Button
          variant="secondary"
          disabled={offset === 0}
          onclick={() => (offset = Math.max(0, offset - PAGE_SIZE))}
        >
          {t('activity.previous')}
        </Button>
        <span class="range">
          {t('activity.range', {
            first: page.total === 0 ? 0 : offset + 1,
            last: Math.min(offset + PAGE_SIZE, page.total),
            total: page.total,
          })}
        </span>
        <Button
          variant="secondary"
          disabled={offset + PAGE_SIZE >= page.total}
          onclick={() => (offset = offset + PAGE_SIZE)}
        >
          {t('activity.next')}
        </Button>
      </nav>
    {/if}
  {/if}
</Panel>

<style>
  .filter {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    justify-content: space-between;
    gap: var(--space-3) var(--space-4);
    margin-bottom: var(--space-4);
  }

  .filter > :global(:first-child) {
    flex: 0 1 20rem;
  }

  .to-progress {
    padding-bottom: var(--space-2);
  }

  .pager {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-4);
    margin-top: var(--space-4);
    padding-top: var(--space-4);
    border-top: var(--border-width) solid var(--border);
  }

  .range {
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    color: var(--text-muted);
  }
</style>
