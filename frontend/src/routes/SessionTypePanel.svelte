<script lang="ts">
  /**
   * One session's type, said in plain words, and the athlete's own choice beside it.
   *
   * Every figure in the sentence was stored with the answer by the backend; this panel only
   * chooses the sentence (`lib/sessionType.ts`) and writes the figures in the active language and
   * unit system. The athlete's choice is saved as soon as it is made, and it wins over the rules
   * for ever.
   */
  import { setSessionType, type SessionTypeAnswer } from '../lib/api'
  import Badge from '../lib/components/Badge.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import {
    formatDate,
    formatDuration,
    formatNumber,
    getLanguage,
    t,
  } from '../lib/i18n/index.svelte'
  import { basis, explain, SESSION_TYPES, type Explanation, type Figure } from '../lib/sessionType'
  import { measureOf } from '../lib/sport'
  import { formatDistance, formatPace, formatSpeed, formatSwimPace } from '../lib/units.svelte'

  let { answer: given }: { answer: SessionTypeAnswer } = $props()

  // The answer the panel shows: the one the screen loaded, then whatever a save returned.
  let saved = $state<SessionTypeAnswer | null>(null)
  const answer = $derived(saved && saved.activity_id === given.activity_id ? saved : given)
  let saving = $state(false)
  let failure = $state<string | null>(null)

  const RULES = ''

  function typeLabel(type: string | null): string {
    return type ? t(`sessionType.types.${type}`) : t('sessionType.notTyped')
  }

  function inSentence(type: string | null): string {
    return typeLabel(type).toLocaleLowerCase(getLanguage())
  }

  function written(figure: Figure): string | number {
    const value = figure.value
    switch (figure.kind) {
      case 'count':
        // A number, so `t` can choose the plural form; it groups the digits itself.
        return Number(value)
      case 'duration':
        return formatDuration(Number(value))
      case 'distance': {
        const distance = formatDistance(Number(value))
        return `${distance.value} ${distance.unit}`
      }
      case 'bpm':
        return `${formatNumber(Number(value))} ${t('units.bpm')}`
      case 'date':
        return formatDate(String(value), 'long')
      case 'rate': {
        const measure = measureOf(answer.sport)
        const speed = Number(value)
        const rate =
          measure === 'swimPace'
            ? formatSwimPace(speed)
            : measure === 'pace'
              ? formatPace(speed)
              : formatSpeed(speed)
        return `${rate.value} ${rate.unit}`
      }
    }
  }

  function sentence(found: Explanation | null, prefix: string): string | null {
    if (!found) return null
    const params: Record<string, string | number> = {}
    for (const [name, figure] of Object.entries(found.figures)) params[name] = written(figure)
    return t(`${prefix}${found.key}`, params)
  }

  const why = $derived(sentence(explain(answer), 'sessionType.why.'))
  const against = $derived(sentence(basis(answer), 'sessionType.'))

  const options = $derived([
    {
      value: RULES,
      label: answer.rules_type
        ? t('sessionType.useRules', { type: inSentence(answer.rules_type) })
        : t('sessionType.useRulesNone'),
    },
    ...SESSION_TYPES.map((type) => ({ value: type, label: typeLabel(type) })),
  ])

  async function choose(value: string) {
    saving = true
    failure = null
    try {
      saved = await setSessionType(answer.activity_id, value === RULES ? null : value)
    } catch (error) {
      failure = error instanceof Error ? error.message : 'request_failed'
    } finally {
      saving = false
    }
  }
</script>

<Panel title={t('sessionType.title')}>
  {#snippet actions()}
    <span data-testid="session-type">
      <Badge tone={answer.session_type === 'unclassified' ? 'neutral' : 'accent'}>
        {typeLabel(answer.session_type)}
      </Badge>
    </span>
  {/snippet}
  <div class="body">
    {#if answer.override_type}
      <p class="yours" data-testid="session-type-yours">
        {answer.rules_type
          ? t('sessionType.yours', { type: inSentence(answer.rules_type) })
          : t('sessionType.yoursOnly')}
      </p>
    {/if}
    {#if why}<p data-testid="session-type-why">{why}</p>{/if}
    {#if against}<p class="basis" data-testid="session-type-basis">{against}</p>{/if}
    <div class="choose">
      <SelectField
        label={t('sessionType.choose')}
        value={answer.override_type ?? RULES}
        {options}
        disabled={saving}
        hint={t('sessionType.raceHint')}
        testid="session-type-choose"
        onchange={choose}
      />
    </div>
    {#if failure}<p class="failure" role="alert">{t(`error.${failure}`)}</p>{/if}
  </div>
</Panel>

<style>
  .body {
    display: grid;
    gap: var(--space-3);
    max-width: 72ch;
  }

  p {
    margin: 0;
  }

  .basis,
  .yours {
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .choose {
    max-width: 20rem;
  }

  .failure {
    color: var(--danger);
    font-size: var(--text-sm);
  }
</style>
