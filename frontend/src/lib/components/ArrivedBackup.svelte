<script lang="ts">
  /**
   * A backup turned up in the folder that this computer did not put there.
   *
   * Two computers sharing a folder through a sync client is last-backup-wins, and the one that
   * was switched off has no way of knowing. So this says so once, at the top of whatever screen
   * the person opened, and offers the Data screen -- never a restore from here. A restore
   * replaces every row in the database, and the summary with its row counts is part of how that
   * decision is made, so it stays where it already is rather than being duplicated into a bar.
   *
   * Dismissal is permanent for this file and everything older, so this is not a thing to put up
   * with: once answered it does not come back.
   */
  import Button from './Button.svelte'
  import Icon from './Icon.svelte'
  import { formatDateTime, t } from '../i18n/index.svelte'
  import { navigate } from '../router.svelte'

  const {
    filename,
    createdAt,
    tooNew,
    ondismiss,
  }: {
    filename: string
    createdAt: string
    tooNew: boolean
    ondismiss: () => void
  } = $props()
</script>

<aside class="arrived" data-testid="arrived-backup">
  <Icon name="info" size={16} />
  <p>
    {tooNew
      ? t('data.arrivedTooNew', { when: formatDateTime(createdAt) })
      : t('data.arrived', { when: formatDateTime(createdAt) })}
    <code>{filename}</code>
  </p>
  <div class="actions">
    {#if !tooNew}
      <Button variant="secondary" onclick={() => navigate('/data')} data-testid="arrived-open">
        {t('data.arrivedOpen')}
      </Button>
    {/if}
    <Button variant="quiet" onclick={ondismiss} data-testid="arrived-dismiss">
      {t('data.arrivedDismiss')}
    </Button>
  </div>
</aside>

<style>
  /*
   * A row, not a card: this sits above content that is itself panelled, and a panel around a
   * panel is what the design rules forbid. The accent is a left edge and a tinted background,
   * both from tokens, so it reads as an aside rather than as an error.
   */
  .arrived {
    display: flex;
    gap: var(--space-3);
    align-items: center;
    flex-wrap: wrap;
    padding: var(--space-3) var(--space-4);
    margin-bottom: var(--space-5);
    border-left: var(--border-width-thick) solid var(--info);
    border-radius: var(--radius);
    background: var(--info-subtle);
    color: var(--text);
  }

  p {
    flex: 1 1 24rem;
    min-width: 0;
    margin: 0;
    font-size: var(--text-sm);
  }

  code {
    overflow-wrap: anywhere;
  }

  .actions {
    display: flex;
    gap: var(--space-2);
    flex-wrap: wrap;
  }
</style>
