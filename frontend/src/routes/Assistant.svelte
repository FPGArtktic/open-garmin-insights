<script lang="ts">
  /**
   * A conversation with the assistant about the person's own data.
   *
   * The reply is **text, shown as text**: never parsed as Markdown, never put into the page as
   * markup. A model's output is the one string on this screen nobody in this project wrote, and
   * the prompt asks it for plain text, so there is nothing to render and something to refuse.
   *
   * Every tool the model called is listed under its answer, because the point of the rules in the
   * tool contracts is that an answer can be traced to the figures it was built from.
   */
  import {
    ApiError,
    askAssistant,
    getAssistantStatus,
    type AssistantAnswer,
    type AssistantStatus,
  } from '../lib/api'
  import { newExchange, session, startOver } from '../lib/assistant.svelte'
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import EmptyState from '../lib/components/EmptyState.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import TextArea from '../lib/components/TextArea.svelte'
  import { getLanguage, t } from '../lib/i18n/index.svelte'
  import { link } from '../lib/router.svelte'
  import { getUnits } from '../lib/units.svelte'

  const MAX_CHARS = 8000

  let status = $state<AssistantStatus | null>(null)
  let failure = $state('')
  let loading = $state(true)
  let question = $state('')
  let asking = $state(false)

  async function load() {
    try {
      status = await getAssistantStatus()
      // A conversation belongs to the model that wrote it; the server ends it on a change, and
      // the screen follows rather than showing an exchange the next question cannot continue.
      if (session.model && session.model !== `${status.backend}:${status.model}`) startOver()
      failure = ''
    } catch (error) {
      failure = error instanceof ApiError ? error.code : 'unexpected_error'
    } finally {
      loading = false
    }
  }

  async function ask() {
    const message = question.trim()
    if (!message || asking || !status || status.problem) return
    session.exchanges.push(newExchange(message))
    // The proxy the array now holds, not the object pushed: only a change made through the proxy
    // reaches the screen.
    const live = session.exchanges[session.exchanges.length - 1]
    if (!live) return
    question = ''
    asking = true
    try {
      const answer: AssistantAnswer = await askAssistant({
        message,
        conversation_id: session.conversationId || undefined,
        language: getLanguage(),
        units: getUnits(),
      })
      session.conversationId = answer.conversation_id
      session.model = `${answer.backend}:${answer.model}`
      live.answer = answer
    } catch (error) {
      const code = error instanceof ApiError ? error.code : 'unexpected_error'
      live.error = code
      // The server no longer holds it, so the next question has to start a new one.
      if (code === 'assistant_conversation_gone') session.conversationId = ''
      // The question was not answered; give it back so it need not be typed again.
      if (!question) question = message
    } finally {
      asking = false
    }
  }

  function argumentsText(value: unknown): string {
    if (value === null || value === undefined) return ''
    if (typeof value === 'object' && Object.keys(value as object).length === 0) return ''
    return JSON.stringify(value)
  }

  $effect(() => {
    void load()
  })
</script>

<div class="screen">
  {#if loading}
    <LoadingState label={t('state.loading')} rows={3} />
  {:else if failure}
    <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
  {:else if status}
    {#if status.problem}
      <Panel title={t('assistant.notReadyTitle')} testid="assistant-not-ready">
        <p class="sentence">{t(`error.${status.problem}`)}</p>
        <p class="note">{t('assistant.notReadyNote')}</p>
        <div class="actions">
          <a class="go" href="/settings" use:link data-testid="assistant-settings-link">
            {t('assistant.openSettings')}
          </a>
        </div>
      </Panel>
    {:else}
      <Panel
        title={t('assistant.conversationTitle')}
        description={status.backend === 'claude'
          ? t('assistant.usingClaude', { model: status.model })
          : t('assistant.usingLocal', { model: status.model })}
        testid="assistant-conversation"
        busy={asking}
      >
        {#snippet actions()}
          <Button
            variant="quiet"
            disabled={asking || session.exchanges.length === 0}
            onclick={startOver}
            data-testid="assistant-start-over"
          >
            {t('assistant.startOver')}
          </Button>
        {/snippet}

        {#if status.backend === 'claude'}
          <p class="note" data-testid="assistant-claude-note">{t('assistant.claudeNote')}</p>
        {:else}
          <p class="note">{t('assistant.localNote')}</p>
        {/if}

        {#if session.exchanges.length === 0}
          <EmptyState title={t('assistant.emptyTitle')} body={t('assistant.emptyBody')} />
        {:else}
          <ol class="exchanges" data-testid="assistant-exchanges">
            {#each session.exchanges as exchange (exchange.id)}
              <li class="exchange">
                <div class="turn person">
                  <p class="who">{t('assistant.you')}</p>
                  <p class="text">{exchange.question}</p>
                </div>
                <div class="turn reply" aria-live="polite">
                  <p class="who">{t('assistant.assistant')}</p>
                  {#if exchange.answer}
                    {#if exchange.answer.reply}
                      <p class="text" data-testid="assistant-reply">{exchange.answer.reply}</p>
                    {/if}
                    {#if exchange.answer.stop !== 'done'}
                      <p class="stopped" data-testid="assistant-stopped">
                        {t(`assistant.stop.${exchange.answer.stop}`)}
                      </p>
                    {/if}
                    {#if exchange.answer.steps.length}
                      <details class="steps" data-testid="assistant-steps">
                        <summary>
                          {t('assistant.steps', { count: exchange.answer.steps.length })}
                        </summary>
                        <ul>
                          {#each exchange.answer.steps as step, position (position)}
                            <li>
                              <span class="tool">{step.tool}</span>
                              {#if argumentsText(step.arguments)}
                                <span class="arguments">{argumentsText(step.arguments)}</span>
                              {/if}
                              {#if !step.ok}
                                <Badge tone="warning">{t('assistant.stepFailed')}</Badge>
                                {#if step.error}<span class="arguments">{step.error}</span>{/if}
                              {/if}
                            </li>
                          {/each}
                        </ul>
                      </details>
                    {/if}
                  {:else if exchange.error}
                    <p class="failed" data-testid="assistant-error">
                      {t(`error.${exchange.error}`)}
                    </p>
                  {:else}
                    <p class="note">{t('assistant.asking')}</p>
                  {/if}
                </div>
              </li>
            {/each}
          </ol>
        {/if}

        <div class="ask">
          <TextArea
            bind:value={question}
            label={t('assistant.question')}
            hint={t('assistant.questionHint')}
            maxlength={MAX_CHARS}
            rows={3}
            testid="assistant-question"
            onsubmit={ask}
          />
          <div class="actions">
            <Button
              variant="primary"
              disabled={asking || !question.trim()}
              onclick={ask}
              data-testid="assistant-ask"
            >
              {asking ? t('assistant.asking') : t('assistant.ask')}
            </Button>
          </div>
        </div>
        <p class="note">{t('assistant.memoryNote')} {t('assistant.medicalNote')}</p>
      </Panel>
    {/if}
  {/if}
</div>

<style>
  .screen {
    display: flex;
    flex-direction: column;
    gap: var(--space-5);
  }

  .sentence {
    margin: 0;
  }

  .note {
    margin: var(--space-3) 0 0;
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .actions {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    margin-top: var(--space-3);
  }

  .go {
    color: var(--accent);
    font-weight: var(--weight-strong);
  }

  .exchanges {
    list-style: none;
    margin: var(--space-4) 0 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }

  .exchange {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    padding-bottom: var(--space-4);
    border-bottom: var(--border-width) solid var(--border);
  }

  .turn {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }

  .who {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-sm);
    font-weight: var(--weight-strong);
  }

  .text {
    margin: 0;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .stopped,
  .failed {
    margin: 0;
    font-size: var(--text-sm);
  }

  .stopped {
    color: var(--warning);
  }

  .failed {
    color: var(--danger);
  }

  .steps {
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .steps summary {
    cursor: pointer;
  }

  .steps ul {
    list-style: none;
    margin: var(--space-2) 0 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }

  .steps li {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: var(--space-2);
  }

  .tool,
  .arguments {
    font-family: var(--font-mono);
    overflow-wrap: anywhere;
  }

  .tool {
    color: var(--text);
  }

  .ask {
    margin-top: var(--space-4);
  }
</style>
