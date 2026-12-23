<script lang="ts">
  /** Dispatches between the list, progress by type and one activity, from the path alone. */
  import { currentPath } from '../lib/router.svelte'
  import ActivityDetail from './ActivityDetail.svelte'
  import ActivityList from './ActivityList.svelte'
  import Progress from './Progress.svelte'

  const PREFIX = '/activities/'
  /**
   * Checked before an activity id. No importer produces the id `progress` -- an uploaded file's
   * id starts `fit-` and a synced one is Garmin's number -- so the path cannot hide an activity.
   */
  const PROGRESS = '/activities/progress'
  const activityId = $derived(
    currentPath().startsWith(PREFIX) ? decodeURIComponent(currentPath().slice(PREFIX.length)) : '',
  )
</script>

{#if currentPath() === PROGRESS}
  <Progress />
{:else if activityId}
  {#key activityId}
    <ActivityDetail {activityId} />
  {/key}
{:else}
  <ActivityList />
{/if}
