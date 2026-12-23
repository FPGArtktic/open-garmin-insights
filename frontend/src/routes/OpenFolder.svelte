<script lang="ts">
  /**
   * "Open folder", beside a line that names one of the application's folders. The server asks the
   * desktop's file manager to show it; a person who has never used a terminal should not have to
   * retype a path to find the file that was just written.
   */
  import { ApiError, openFolder } from '../lib/api'
  import Button from '../lib/components/Button.svelte'
  import { t } from '../lib/i18n/index.svelte'

  let { which, testid }: { which: 'backups' | 'exports'; testid: string } = $props()

  let busy = $state(false)
  let failure = $state('')

  async function open() {
    busy = true
    failure = ''
    try {
      await openFolder(which)
    } catch (error) {
      failure = error instanceof ApiError ? error.code : 'request_failed'
    } finally {
      busy = false
    }
  }
</script>

<span class="open-folder">
  <Button variant="quiet" disabled={busy} onclick={open} data-testid={testid}>
    {t('data.openFolder')}
  </Button>
  {#if failure}
    <span class="failure" role="alert" data-testid={`${testid}-failure`}>{t(`error.${failure}`)}</span>
  {/if}
</span>

<style>
  .open-folder {
    display: inline-flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }

  .failure {
    color: var(--danger);
    font-size: var(--text-sm);
  }
</style>
