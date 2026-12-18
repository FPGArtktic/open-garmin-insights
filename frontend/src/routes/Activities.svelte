<script lang="ts">
  /** Dispatches between the list and one activity, from the path alone. */
  import { currentPath } from '../lib/router.svelte'
  import ActivityDetail from './ActivityDetail.svelte'
  import ActivityList from './ActivityList.svelte'

  const PREFIX = '/activities/'
  const activityId = $derived(
    currentPath().startsWith(PREFIX) ? decodeURIComponent(currentPath().slice(PREFIX.length)) : '',
  )
</script>

{#if activityId}
  {#key activityId}
    <ActivityDetail {activityId} />
  {/key}
{:else}
  <ActivityList />
{/if}
