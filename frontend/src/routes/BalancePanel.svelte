<script lang="ts">
  /**
   * Energy eaten against energy burned: the diary's day, and the week that ends on it.
   *
   * Every rule about which day gets a balance is the server's (`analytics/balance.py`), so this
   * panel only says what it was told. What it adds is the wording: a day without a balance says
   * why, in a sentence, because a dash alone reads as a zero and a zero here would be a deficit
   * or a surplus that never happened.
   */
  import Badge from '../lib/components/Badge.svelte'
  import DataTable, { type Column, type Row } from '../lib/components/DataTable.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import StatRow, { type Stat } from '../lib/components/StatRow.svelte'
  import {
    getBalance,
    getMeta,
    type BalanceDay,
    type BalanceGap,
    type BalanceResponse,
  } from '../lib/api'
  import { formatDate, formatNumber, t } from '../lib/i18n/index.svelte'

  /** How many days the table shows, ending on the diary's day. */
  const WINDOW_DAYS = 7

  let {
    day,
    version = 0,
  }: {
    /** The diary's day, as the server named it. */
    day: string
    /** Raised by the diary whenever an entry changes, so the eaten figure follows it. */
    version?: number
  } = $props()

  let data = $state<BalanceResponse | null>(null)
  let offline = $state(false)
  let failure = $state<string | null>(null)

  $effect(() => {
    const asked = day
    void version
    if (!asked) return
    let cancelled = false
    void (async () => {
      failure = null
      try {
        const [meta, balance] = await Promise.all([getMeta(), getBalance(asked, WINDOW_DAYS)])
        if (cancelled) return
        offline = meta.offline
        data = balance
      } catch (error) {
        if (!cancelled) failure = error instanceof Error ? error.message : 'error'
      }
    })()
    return () => {
      cancelled = true
    }
  })

  const whole = (value: number) => formatNumber(Math.round(value))

  /** A balance with its sign always written, so a surplus cannot be read as a deficit. */
  function signed(value: number): string {
    const rounded = Math.round(value)
    if (rounded === 0) return formatNumber(0)
    return `${rounded > 0 ? '+' : '−'}${formatNumber(Math.abs(rounded))}`
  }

  function verdict(value: number): string {
    const rounded = Math.round(value)
    if (rounded === 0) return t('balance.even')
    return rounded < 0 ? t('balance.deficit') : t('balance.surplus')
  }

  /**
   * The reasons a day has no balance, the one that matters most first. A day that is not over
   * would have no balance whatever else were true of it, so it leads; a missing diary comes next
   * because it is the one the reader can put right on this screen.
   */
  const GAP_ORDER: BalanceGap[] = ['day_not_over', 'not_logged', 'no_expenditure']
  const ordered = (gaps: BalanceGap[]) => GAP_ORDER.filter((gap) => gaps.includes(gap))

  const chosen = $derived<BalanceDay | null>(
    data?.days.find((row) => row.day === data?.last_day) ?? null,
  )

  /** A figure and its unit, or a bare dash: a unit beside nothing reads as a measurement of it. */
  function kcal(label: string, value: number | null, shown: (value: number) => string): Stat {
    return value == null
      ? { label, value: '–', tone: 'muted' }
      : { label, value: shown(value), unit: t('units.kcal') }
  }

  const stats = $derived<Stat[]>(
    !chosen
      ? []
      : [
          kcal(
            (chosen.intake_estimated_kcal ?? 0) > 0 ? t('balance.eatenGuessed') : t('balance.eaten'),
            chosen.intake_kcal,
            whole,
          ),
          kcal(t('balance.burned'), chosen.expenditure_kcal, whole),
          kcal(
            chosen.balance_kcal == null
              ? t('balance.balance')
              : `${t('balance.balance')} · ${verdict(chosen.balance_kcal)}`,
            chosen.balance_kcal,
            signed,
          ),
        ],
  )

  const columns = $derived<Column[]>([
    { key: 'day', label: t('balance.day') },
    {
      key: 'eaten',
      label: `${t('balance.eaten')} (${t('units.kcal')})`,
      numeric: true,
      sub: 'guessed',
    },
    { key: 'burned', label: `${t('balance.burned')} (${t('units.kcal')})`, numeric: true },
    { key: 'balance', label: `${t('balance.balance')} (${t('units.kcal')})`, numeric: true },
  ])

  const rows = $derived<Row[]>(
    (data?.days ?? [])
      .slice()
      .reverse()
      .map((row) => ({
        day: formatDate(row.day),
        eaten: row.intake_kcal == null ? '–' : whole(row.intake_kcal),
        // How much of a day's figure is a guess, under the figure itself: a balance built on
        // guesses reads exactly like a measured one unless the row says so.
        ...((row.intake_estimated_kcal ?? 0) > 0
          ? { guessed: t('balance.guessedShort', { kcal: whole(row.intake_estimated_kcal ?? 0) }) }
          : {}),
        burned: row.expenditure_kcal == null ? '–' : whole(row.expenditure_kcal),
        // The weightiest reason is enough in a cell; the chosen day gets every one in full.
        balance:
          row.balance_kcal == null
            ? t(`balance.short.${ordered(row.gaps)[0]}`)
            : signed(row.balance_kcal),
      })),
  )

  /** No day in the range has Garmin's figure: say where it comes from, once. */
  const nothingBurned = $derived(
    !!data && data.days.every((row) => row.expenditure_kcal == null),
  )
</script>

<Panel title={t('balance.title')} testid="balance" busy={!data && !failure}>
  {#snippet actions()}
    {#if data}
      <Badge>{t('balance.window', { count: data.summary.days })}</Badge>
    {/if}
  {/snippet}

  {#if failure}
    <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
  {:else if !data || !chosen}
    <LoadingState label={t('state.loading')} rows={3} />
  {:else}
    <div data-testid="balance-day">
      <StatRow {stats} />
    </div>
    {#if (chosen.intake_estimated_kcal ?? 0) > 0 && chosen.intake_kcal != null}
      <p class="note" data-testid="balance-day-estimated">
        {t('balance.dayEstimated', {
          eaten: whole(chosen.intake_kcal),
          kcal: whole(chosen.intake_estimated_kcal ?? 0),
        })}
        {#if chosen.unconfirmed > 0}
          {t('nutrition.unconfirmedEntries', { count: chosen.unconfirmed })}
        {/if}
      </p>
    {/if}
    {#each ordered(chosen.gaps) as gap (gap)}
      <p class="note" data-testid="balance-gap-{gap}">{t(`balance.gap.${gap}`)}</p>
    {/each}

    <div class="table" data-testid="balance-days">
      <DataTable {columns} {rows} caption={t('balance.title')} />
    </div>

    <p class="summary" data-testid="balance-summary">
      {#if data.summary.counted_days > 0 && data.summary.mean_balance_kcal != null}
        {t('balance.mean', {
          count: data.summary.counted_days,
          days: data.summary.days,
          mean: signed(data.summary.mean_balance_kcal),
        })}
      {:else}
        {t('balance.noneCounted', { days: data.summary.days })}
      {/if}
    </p>
    {#if (data.summary.intake_estimated_kcal ?? 0) > 0}
      <p class="note" data-testid="balance-estimated">
        {t('balance.estimatedPart', { kcal: whole(data.summary.intake_estimated_kcal ?? 0) })}
      </p>
    {/if}
    {#if nothingBurned}
      <p class="note" data-testid="balance-wherefrom">
        {offline ? t('balance.whereFromOffline') : t('balance.whereFrom')}
      </p>
    {/if}
    <p class="note" data-testid="balance-burned-note">{t('balance.burnedNote')}</p>
  {/if}
</Panel>

<style>
  .table {
    margin-top: var(--space-4);
  }

  .summary {
    margin: var(--space-4) 0 0;
  }

  .note {
    margin: var(--space-2) 0 0;
    color: var(--text-muted);
    font-size: var(--text-sm);
  }
</style>
