<script lang="ts">
  /**
   * The diary's meals: renamed, added, put in order and removed.
   *
   * The rows are the user's own, seeded once in the language the database was created in, so this
   * is where a diary started in English and read in Polish is put right. A meal that holds entries
   * cannot be removed -- they would vanish from every day they were logged on -- so its row says
   * how many there are instead of offering a button the server would only refuse.
   *
   * Every change is sent at once and the list is read back afterwards, so what the panel shows is
   * always what the database holds, including the order a second tab may have changed.
   */
  import { onMount } from 'svelte'
  import {
    addMealSlot,
    ApiError,
    getMealSlots,
    orderMealSlots,
    removeMealSlot,
    renameMealSlot,
    MEAL_SLOTS_MAX,
    type EditableMealSlot,
  } from '../lib/api'
  import Button from '../lib/components/Button.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import Icon from '../lib/components/Icon.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import { t } from '../lib/i18n/index.svelte'

  let slots = $state<EditableMealSlot[] | null>(null)
  let names = $state<Record<number, string>>({})
  let loadFailure = $state('')
  let failure = $state('')
  let busy = $state(false)
  let newName = $state('')

  function codeOf(error: unknown): string {
    return error instanceof ApiError ? error.code : 'request_failed'
  }

  /** The list as read; a name being typed survives a refusal, so it can be corrected. */
  function take(rows: EditableMealSlot[], keepTyped = false) {
    slots = rows
    names = Object.fromEntries(
      rows.map((slot) => [
        slot.meal_slot_id,
        keepTyped ? (names[slot.meal_slot_id] ?? slot.name) : slot.name,
      ]),
    )
  }

  async function load() {
    loadFailure = ''
    try {
      take(await getMealSlots())
    } catch (error) {
      loadFailure = codeOf(error)
    }
  }

  onMount(load)

  /**
   * One change, then the list as the database now holds it -- after a refusal too, because the
   * likeliest reason for one is that another tab changed the meals, and the sentence for a
   * refused order says the list has been read again.
   */
  async function change(action: () => Promise<unknown>): Promise<boolean> {
    busy = true
    failure = ''
    let done = false
    try {
      await action()
      done = true
    } catch (error) {
      failure = codeOf(error)
    }
    try {
      take(await getMealSlots(), !done)
    } catch (error) {
      failure ||= codeOf(error)
    } finally {
      busy = false
    }
    return done
  }

  function renamed(slot: EditableMealSlot): boolean {
    const name = (names[slot.meal_slot_id] ?? '').trim()
    return name !== '' && name !== slot.name
  }

  function rename(slot: EditableMealSlot) {
    const name = (names[slot.meal_slot_id] ?? '').trim()
    void change(() => renameMealSlot(slot.meal_slot_id, name))
  }

  function move(index: number, by: -1 | 1) {
    if (!slots) return
    const order = slots.map((slot) => slot.meal_slot_id)
    const target = index + by
    if (target < 0 || target >= order.length) return
    ;[order[index], order[target]] = [order[target] as number, order[index] as number]
    void change(() => orderMealSlots(order))
  }

  function remove(slot: EditableMealSlot) {
    void change(() => removeMealSlot(slot.meal_slot_id))
  }

  async function add() {
    if (await change(() => addMealSlot(newName.trim()))) newName = ''
  }
</script>

<Panel
  title={t('settings.mealsTitle')}
  description={t('settings.mealsNote')}
  testid="meal-slots"
  {busy}
>
  {#if loadFailure}
    <ErrorState title={t('state.errorTitle')} message={t(`error.${loadFailure}`)} />
  {:else if !slots}
    <LoadingState label={t('state.loading')} rows={3} />
  {:else}
    <ol class="slots">
      {#each slots as slot, index (slot.meal_slot_id)}
        <li class="slot" data-testid="meal-slot-{slot.meal_slot_id}">
          <!-- A form, so Enter in the field saves the name as the button does. -->
          <form
            class="rename"
            onsubmit={(event) => {
              event.preventDefault()
              if (renamed(slot)) rename(slot)
            }}
          >
            <div class="name">
              <TextField
                bind:value={names[slot.meal_slot_id]}
                label={t('settings.mealLabel', { position: index + 1 })}
                testid="meal-slot-name-{slot.meal_slot_id}"
                disabled={busy}
              />
            </div>
            <!-- Shown only once the name has been changed, so six meals do not carry six greyed
                 buttons; its room is kept, so the field does not jump when it appears. -->
            <span class="save" class:idle={!renamed(slot)}>
              <Button
                type="submit"
                disabled={busy || !renamed(slot)}
                data-testid="meal-slot-save-{slot.meal_slot_id}"
              >
                {t('settings.mealSave')}
              </Button>
            </span>
          </form>
          <div class="actions">
            <Button
              variant="quiet"
              disabled={busy || index === 0}
              onclick={() => move(index, -1)}
              aria-label={t('settings.mealUp', { name: slot.name })}
              data-testid="meal-slot-up-{slot.meal_slot_id}"
            >
              <Icon name="chevron-up" size={16} />
            </Button>
            <Button
              variant="quiet"
              disabled={busy || index === slots.length - 1}
              onclick={() => move(index, 1)}
              aria-label={t('settings.mealDown', { name: slot.name })}
              data-testid="meal-slot-down-{slot.meal_slot_id}"
            >
              <Icon name="chevron-down" size={16} />
            </Button>
            {#if slot.entries > 0}
              <span class="kept" data-testid="meal-slot-entries-{slot.meal_slot_id}">
                {t('settings.mealEntries', { count: slot.entries })}
              </span>
            {:else}
              <Button
                variant="quiet"
                disabled={busy || slots.length === 1}
                onclick={() => remove(slot)}
                aria-label={t('settings.mealRemove', { name: slot.name })}
                data-testid="meal-slot-remove-{slot.meal_slot_id}"
              >
                <Icon name="trash" size={16} />
              </Button>
            {/if}
          </div>
        </li>
      {/each}
    </ol>

    {#if slots.length < MEAL_SLOTS_MAX}
      <form
        class="new"
        onsubmit={(event) => {
          event.preventDefault()
          void add()
        }}
      >
        <div class="name">
          <TextField
            bind:value={newName}
            label={t('settings.mealNew')}
            testid="meal-slot-new"
            disabled={busy}
          />
        </div>
        <Button
          type="submit"
          disabled={busy || newName.trim() === ''}
          data-testid="meal-slot-add"
        >
          {t('settings.mealAdd')}
        </Button>
      </form>
    {:else}
      <p class="note">{t('settings.mealsFull', { count: MEAL_SLOTS_MAX })}</p>
    {/if}

    {#if failure}
      <p class="failure" role="alert" data-testid="meal-slots-failure">
        {t(`error.${failure}`)}
      </p>
    {/if}
  {/if}
</Panel>

<style>
  .slots {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: var(--space-3);
  }

  .slot,
  .new,
  .rename {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: var(--space-2);
  }

  .rename {
    flex: 1 1 0;
    min-width: 0;
  }

  /* `visibility` rather than `display`: the room stays, and a hidden button is out of the tab
     order and the accessibility tree, so nobody tabs onto a control that does nothing. */
  .save.idle {
    visibility: hidden;
  }

  .new {
    margin-top: var(--space-4);
  }

  .name {
    flex: 1 1 0;
    min-width: 0;
  }

  .actions {
    display: flex;
    align-items: center;
    gap: var(--space-1);
  }

  .kept,
  .note {
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .kept {
    padding-inline: var(--space-2);
  }

  .note {
    margin: var(--space-4) 0 0;
  }

  .failure {
    margin: var(--space-3) 0 0;
    color: var(--danger);
  }
</style>
