<script lang="ts">
  /**
   * /dev/components - every shared component, in whichever theme and language the header is set
   * to. Built before any feature screen so the parts are settled first, and used as the source
   * for the review screenshots.
   */
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import ConfirmDialog from '../lib/components/ConfirmDialog.svelte'
  import ArrivedBackup from '../lib/components/ArrivedBackup.svelte'
  import DataTable from '../lib/components/DataTable.svelte'
  import EmptyState from '../lib/components/EmptyState.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import Icon from '../lib/components/Icon.svelte'
  import { ICON_NAMES } from '../lib/components/icon-names'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import ProgressBar from '../lib/components/ProgressBar.svelte'
  import Ring from '../lib/components/Ring.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import StatRow from '../lib/components/StatRow.svelte'
  import TextArea from '../lib/components/TextArea.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import Toggle from '../lib/components/Toggle.svelte'
  import { formatDuration, formatNumber, t } from '../lib/i18n/index.svelte'
  import { formatDistance } from '../lib/units.svelte'

  let toggleOn = $state(true)
  let toggleOff = $state(false)
  let text = $state('')
  let weight = $state('80.4')
  let selected = $state('running')
  let dialogOpen = $state(false)

  const stats = $derived([
    { label: t('activity.distance'), ...formatDistance(10400) },
    { label: t('activity.duration'), value: formatDuration(3245), unit: '' },
    { label: t('activity.avgHeartRate'), value: formatNumber(148), unit: t('units.bpm'), tone: 'accent' as const },
    { label: t('activity.energy'), value: formatNumber(735), unit: t('units.kcal') },
  ])

  const columns = $derived([
    { key: 'date', label: t('common.today'), sub: 'note' },
    { key: 'sport', label: t('gallery.sportColours') },
    { key: 'distance', label: t('activity.distance'), numeric: true },
    { key: 'duration', label: t('activity.duration'), numeric: true },
    { key: 'hr', label: t('activity.avgHeartRate'), numeric: true },
  ])

  const rows = $derived([
    { date: '2026-12-18', sport: t('sport.running'), note: t('gallery.tableSub'), distance: formatNumber(10.4, 2), duration: formatDuration(3245), hr: '148' },
    { date: '2026-12-17', sport: t('sport.cycling'), note: '', distance: formatNumber(42.15, 2), duration: formatDuration(5280), hr: '131' },
    { date: '2026-12-16', sport: t('sport.swimming'), note: '', distance: formatNumber(1.5, 2), duration: formatDuration(2700), hr: '126' },
    { date: '2026-12-15', sport: t('sport.walking'), note: '', distance: formatNumber(5.39, 2), duration: formatDuration(3425), hr: '105' },
  ])

  // Every token in the sport ramp, in the order `tokens.css` declares them. Kayaking was missing
  // while the token and both translations existed, so the gallery could not have caught a colour
  // that failed its contrast check.
  const sports = [
    'running', 'cycling', 'swimming', 'walking', 'hiking', 'kayaking', 'strength', 'other',
  ]
  // The metric, sleep and zone ramps. They were in `tokens.css` and nowhere here, so a colour
  // that failed its contrast check in one theme had no place it could be caught before shipping
  // -- the same gap that hid the missing kayaking colour, in three more ramps.
  const metrics = ['heart-rate', 'altitude', 'cadence', 'power', 'hrv', 'stress', 'sleep']
  const sleepStages = ['deep', 'light', 'rem', 'awake']
  const zones = [0, 1, 2, 3, 4, 5, 6]
  const surfaces = ['bg', 'bg-raised', 'bg-sunken', 'bg-hover', 'bg-active', 'border', 'border-strong']
  const semantic = ['accent', 'success', 'warning', 'danger', 'info', 'text', 'text-muted', 'text-subtle']
  // The set itself, not a copy of it: a hand-written list here went three icons stale the first
  // time the set grew, and a gallery that omits a component is the one thing it must never do.
  const icons = ICON_NAMES
</script>

<div class="gallery">
  <p class="intro">{t('gallery.intro')}</p>

  <Panel title={t('gallery.buttons')}>
    <div class="cluster">
      <Button variant="primary">{t('common.save')}</Button>
      <Button variant="secondary">{t('common.cancel')}</Button>
      <Button variant="quiet">{t('common.edit')}</Button>
      <Button variant="danger">{t('common.delete')}</Button>
      <Button variant="primary" disabled>{t('gallery.disabled')}</Button>
    </div>
    <div class="cluster spaced">
      <Button variant="secondary"><Icon name="upload" size={16} />{t('nav.data')}</Button>
      <Button variant="primary"><Icon name="plus" size={16} />{t('common.add')}</Button>
      <Button variant="quiet"><Icon name="refresh" size={16} />{t('state.retry')}</Button>
    </div>
  </Panel>

  <Panel title={t('gallery.statRow')} description={t('activity.count', { count: 4 })}>
    <StatRow {stats} />
  </Panel>

  <Panel title={t('gallery.table')}>
    <DataTable {columns} {rows} caption={t('gallery.table')} />
  </Panel>

  <Panel title={t('gallery.tableActions')}>
    <DataTable
      {columns}
      {rows}
      caption={t('gallery.tableActions')}
      actionsLabel={t('common.edit')}
    >
      {#snippet actions()}
        <Button variant="quiet">{t('common.edit')}</Button>
      {/snippet}
    </DataTable>
  </Panel>

  <Panel title={t('gallery.progress')}>
    <div class="split">
      <div class="bars">
        <ProgressBar label={t('units.kcal')} value={1840} target={2400} unit={t('units.kcal')} />
        <ProgressBar label="{t('gallery.primary')} · protein" value={92} target={140} unit={t('units.g')} />
        <ProgressBar label={t('units.ml')} value={2600} target={2000} unit={t('units.ml')} tone="success" />
      </div>
      <div class="rings">
        <Ring label={t('units.kcal')} value={1840} target={2400} unit={t('units.kcal')} />
        <Ring label={t('nav.recovery')} value={62} target={100} unit="%" />
      </div>
    </div>
  </Panel>

  <Panel title={t('gallery.formControls')}>
    <div class="form">
      <TextField bind:value={text} label={t('common.search')} type="search"
        placeholder={t('common.search')} hint={t('state.emptyBody')} />
      <TextField bind:value={weight} label={t('nav.weight')} type="numeric"
        suffix={t('units.kg')} />
      <TextField value="" label={t('nav.weight')} type="numeric" suffix={t('units.kg')}
        error={t('error.invalid')} />
      <TextField value="" label={t('gallery.password')} type="password"
        autocomplete="new-password" hint={t('data.backupPasswordHint')} />
      <TextArea value="" label={t('assistant.question')} hint={t('assistant.questionHint')} />
      <SelectField bind:value={selected} label={t('gallery.sportColours')}
        options={sports.map((s) => ({ value: s, label: t(`sport.${s}`) }))} />
    </div>
    <div class="toggles">
      <Toggle bind:checked={toggleOn} label={t('app.offlineBadge')} description={t('state.emptyBody')} />
      <Toggle bind:checked={toggleOff} label={t('theme.dark')} />
      <Toggle checked={false} label={t('gallery.disabled')} disabled />
    </div>
  </Panel>

  <Panel title={t('gallery.badges')}>
    <div class="cluster">
      <Badge>{t('gallery.quiet')}</Badge>
      <Badge tone="accent">{t('gallery.primary')}</Badge>
      <Badge tone="success">{t('common.confirm')}</Badge>
      <Badge tone="warning">{t('common.estimated')}</Badge>
      <Badge tone="danger">{t('gallery.danger')}</Badge>
      <Badge tone="info">{t('common.toConfirm')}</Badge>
    </div>
  </Panel>

  <Panel title={t('gallery.notice')}>
    <!--
      Drawn outside a Panel in the application, above the content of whatever screen is open.
      Shown inside one here because the gallery is a list of panels, which makes it the one
      place where the rule against a panel inside a panel is deliberately bent.
    -->
    <ArrivedBackup
      filename="open-garmin-insights-20261220-0930.ogibackup"
      createdAt="2026-12-20T09:30:00Z"
      tooNew={false}
      ondismiss={() => {}}
    />
    <ArrivedBackup
      filename="open-garmin-insights-20261220-0930.ogibackup"
      createdAt="2026-12-20T09:30:00Z"
      tooNew={true}
      ondismiss={() => {}}
    />
  </Panel>

  <Panel title={t('gallery.states')}>
    <div class="states">
      <EmptyState title={t('state.emptyTitle')} body={t('state.emptyBody')} />
      <LoadingState label={t('state.loading')} />
      <ErrorState title={t('state.errorTitle')} message={t('error.not_found')} />
    </div>
  </Panel>

  <Panel title={t('gallery.dialog')} description={t('data.confirmTitle')}>
    <Button onclick={() => (dialogOpen = true)} data-testid="open-dialog">
      {t('gallery.dialog')}
    </Button>
    <ConfirmDialog
      bind:open={dialogOpen}
      title={t('data.confirmTitle')}
      confirmLabel={t('data.confirmAccept')}
      onconfirm={() => (dialogOpen = false)}
    >
      <p><strong>{t('data.confirmNotEncrypted')}</strong></p>
      <p>{t('data.confirmGps')}</p>
    </ConfirmDialog>
  </Panel>

  <Panel title={t('gallery.colours')}>
    <ul class="swatches wide">
      {#each surfaces as token (token)}
        <li>
          <span class="swatch bordered" style:background={`var(--${token})`}></span>
          <code>{token}</code>
        </li>
      {/each}
    </ul>
    <ul class="swatches wide spaced">
      {#each semantic as token (token)}
        <li>
          <span class="swatch" style:background={`var(--${token})`}></span>
          <code>{token}</code>
        </li>
      {/each}
    </ul>
  </Panel>

  <Panel title={t('gallery.metricColours')}>
    <ul class="swatches wide">
      {#each metrics as token (token)}
        <li>
          <span class="swatch" style:background={`var(--metric-${token})`}></span>
          <code>metric-{token}</code>
        </li>
      {/each}
    </ul>
  </Panel>

  <Panel title={t('gallery.sleepRamp')}>
    <ul class="swatches wide">
      {#each sleepStages as stage (stage)}
        <li>
          <span class="swatch" style:background={`var(--sleep-${stage})`}></span>
          <code>sleep-{stage}</code>
        </li>
      {/each}
    </ul>
  </Panel>

  <Panel title={t('gallery.zoneRamp')} description={t('gallery.rampNote')}>
    <ul class="swatches wide">
      {#each zones as zone (zone)}
        <li>
          <span class="swatch" style:background={`var(--zone-${zone})`}></span>
          <code>zone-{zone}</code>
        </li>
      {/each}
    </ul>
  </Panel>

  <Panel title={t('gallery.sportColours')}
    description={t('app.notAffiliated')}>
    <ul class="swatches">
      {#each sports as sport (sport)}
        <li>
          <span class="swatch" style:background={`var(--sport-${sport})`}></span>
          <span>{t(`sport.${sport}`)}</span>
        </li>
      {/each}
    </ul>
  </Panel>

  <Panel title={t('nav.components')}>
    <ul class="icons">
      {#each icons as name (name)}
        <li><Icon {name} size={20} /><code>{name}</code></li>
      {/each}
    </ul>
  </Panel>

  <Panel title={t('gallery.typography')}>
    <div class="type">
      <p class="t2xl num">2 400</p>
      <p class="txl num">1 840</p>
      <p class="tlg">{t('gallery.typography')}</p>
      <p class="tbase">{t('gallery.intro')}</p>
      <p class="tsm">{t('state.emptyBody')}</p>
      <p class="txs">{t('app.notAffiliated')}</p>
      <table class="figures">
        <tbody>
          <tr><td class="num">1 234,5</td><td class="num">10,40</td><td class="num">148</td></tr>
          <tr><td class="num">999,0</td><td class="num">4,05</td><td class="num">61</td></tr>
          <tr><td class="num">42,15</td><td class="num">0,75</td><td class="num">105</td></tr>
        </tbody>
      </table>
    </div>
  </Panel>
</div>

<style>
  .gallery {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }

  .intro {
    max-width: 68ch;
    color: var(--text-muted);
  }

  .cluster {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }

  .spaced {
    margin-top: var(--space-3);
  }

  .split {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: var(--space-8);
    align-items: start;
  }

  .bars {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }

  .rings {
    display: flex;
    gap: var(--space-6);
  }

  .form {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: var(--space-4);
  }

  .toggles {
    margin-top: var(--space-4);
    padding-top: var(--space-2);
    border-top: var(--border-width) solid var(--border);
    max-width: 420px;
  }

  .states {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }

  .swatches,
  .icons {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-4);
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .swatches li,
  .icons li {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    font-size: var(--text-sm);
  }

  .icons li {
    width: 150px;
    color: var(--text-muted);
  }

  .icons code {
    font-family: var(--font-mono);
    font-size: var(--text-xs);
  }

  .swatch {
    width: 20px;
    height: 20px;
    border-radius: var(--radius);
  }

  .swatch.bordered {
    border: var(--border-width) solid var(--border-strong);
  }

  .swatches.wide li {
    width: 160px;
  }

  .swatches.spaced {
    margin-top: var(--space-4);
  }

  .swatches code {
    font-family: var(--font-mono);
    font-size: var(--text-xs);
    color: var(--text-muted);
  }

  .type {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }

  .t2xl { font-size: var(--text-2xl); font-weight: var(--weight-strong); line-height: var(--leading-tight); }
  .txl { font-size: var(--text-xl); line-height: var(--leading-tight); }
  .tlg { font-size: var(--text-lg); font-weight: var(--weight-strong); }
  .tbase { font-size: var(--text-base); max-width: 68ch; }
  .tsm { font-size: var(--text-sm); color: var(--text-muted); }
  .txs { font-size: var(--text-xs); color: var(--text-subtle); }

  .figures td {
    padding: var(--space-1) var(--space-4) var(--space-1) 0;
    text-align: right;
  }

  /* 900 px matches the navigation breakpoint. Below it the bars would be squeezed under the
     rings, which the 768 px review screenshot showed clearly. */
  @media (max-width: 900px) {
    .split {
      grid-template-columns: 1fr;
    }

    .rings {
      justify-content: flex-start;
    }
  }
</style>
