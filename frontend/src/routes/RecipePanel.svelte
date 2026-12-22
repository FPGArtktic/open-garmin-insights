<script lang="ts">
  /**
   * Recipes: several of your own products saved as one dish.
   *
   * The panel shows figures it did not compute. A recipe keeps no energy and no macronutrient of
   * its own; the server adds them up from the ingredients' products on every read, so correcting
   * a product corrects every recipe that uses it. Nothing here caches a figure for that reason.
   *
   * Two things this screen has to say out loud, because both are easy to show wrongly:
   *
   * **A recipe with no ingredients has no figures, not figures of zero.** The server sends null
   * for every one of them, and the panel prints a sentence instead of a number. Drawing `0 kcal`
   * would be a measurement of an empty dish, which is a different thing from a dish nobody has
   * filled in yet.
   *
   * **The finished weight is not the ingredients' weight.** Rice takes water up and a bake loses
   * it, so a dish can weigh three times its ingredients or half of them. Both weights are shown
   * whenever they differ, so the cook can see the loss rather than wonder why a portion is
   * heavier than the sum of its parts.
   *
   * Every control here is named `recipe-...`, including the per-row ones. The diary above has
   * its own `edit-{id}` on each entry, and a test selecting on `edit-` prefix hit that instead
   * of this -- which is how a panel with a working button gets a failing suite.
   */
  import {
    ApiError,
    changeRecipe,
    createRecipe,
    getRecipes,
    logRecipe,
    removeRecipe,
    searchFood,
  } from '../lib/api'
  import type { DiarySlot, FoodItem, Recipe } from '../lib/api'
  import Button from '../lib/components/Button.svelte'
  import EmptyState from '../lib/components/EmptyState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import SelectField from '../lib/components/SelectField.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import { formatNumber, t } from '../lib/i18n/index.svelte'

  let {
    day,
    slots,
    onlogged,
  }: {
    /** The day a portion would be logged onto: the one the diary above is showing. */
    day: string
    /** The meal slots, so a portion can be put somewhere without a second request. */
    slots: DiarySlot[]
    /** Called after a portion is logged, so the diary above re-reads its totals. */
    onlogged?: () => void
  } = $props()

  let recipes = $state<Recipe[]>([])
  let failure = $state<string | null>(null)
  let loaded = false

  // -- the editor ----------------------------------------------------
  let editing = $state<number | 'new' | null>(null)
  let name = $state('')
  let portions = $state('1')
  let finished = $state('')
  let note = $state('')
  let lines = $state<{ food_item_id: number; grams: string; name: string }[]>([])
  let query = $state('')
  let matches = $state<FoodItem[]>([])
  let editFailure = $state<string | null>(null)

  // -- logging a portion ---------------------------------------------
  let logging = $state<number | null>(null)
  let slotId = $state('')
  let grams = $state('')
  let logFailure = $state<string | null>(null)

  const whole = (value: number) => formatNumber(Math.round(value))

  async function load(): Promise<void> {
    try {
      recipes = await getRecipes()
      failure = null
    } catch (error) {
      failure = error instanceof ApiError ? error.code : 'request_failed'
    }
  }

  $effect(() => {
    if (loaded) return
    loaded = true
    void load()
  })

  function openNew(): void {
    editing = 'new'
    name = ''
    portions = '1'
    finished = ''
    note = ''
    lines = []
    query = ''
    matches = []
    editFailure = null
  }

  function openEdit(recipe: Recipe): void {
    editing = recipe.recipe_id
    name = recipe.name
    portions = String(recipe.portions)
    finished = recipe.total_weight_g === null ? '' : String(recipe.total_weight_g)
    note = recipe.note ?? ''
    lines = recipe.ingredients.map((row) => ({
      food_item_id: row.food_item_id,
      grams: String(row.grams),
      name: row.name,
    }))
    query = ''
    matches = []
    editFailure = null
  }

  async function runSearch(): Promise<void> {
    const text = query.trim()
    if (!text) {
      matches = []
      return
    }
    try {
      matches = await searchFood(text)
    } catch {
      matches = []
    }
  }

  function addLine(item: FoodItem): void {
    lines = [...lines, { food_item_id: item.food_item_id, grams: '100', name: item.name }]
    query = ''
    matches = []
  }

  function dropLine(index: number): void {
    lines = lines.filter((_, at) => at !== index)
  }

  /** A number the user typed, or null when the field holds nothing usable. */
  function figure(text: string): number | null {
    const value = Number(text.replace(',', '.'))
    return text.trim() !== '' && Number.isFinite(value) && value > 0 ? value : null
  }

  async function save(): Promise<void> {
    const which = editing
    if (which === null) return
    const count = figure(portions)
    if (!name.trim() || count === null) return
    // Not filtered. Dropping a row with an unusable weight would delete an ingredient the cook
    // was in the middle of retyping, without saying anything, so Save is disabled instead until
    // every row carries a weight.
    const weighed = lines.map((line) => ({
      food_item_id: line.food_item_id,
      grams: figure(line.grams),
    }))
    if (weighed.some((line) => line.grams === null)) return
    const ingredients = weighed as { food_item_id: number; grams: number }[]
    const weight = figure(finished)
    try {
      if (which === 'new') {
        await createRecipe({
          name: name.trim(),
          portions: count,
          total_weight_g: weight,
          note: note.trim(),
          ingredients,
        })
      } else {
        // An empty field means the cook took the finished weight away, which is a different
        // instruction from "leave it alone": `null` already means the latter in this API.
        // The note goes as a string, empty or not. `null` means "leave this alone" in this API,
        // so sending it for a cleared field would make a note impossible to take away -- the
        // same trap `clear_total_weight` exists for. The server stores an empty string as null.
        await changeRecipe(which, {
          name: name.trim(),
          portions: count,
          note: note.trim(),
          ingredients,
          ...(weight === null ? { clear_total_weight: true } : { total_weight_g: weight }),
        })
      }
      // Reloaded *before* the editor closes, so the editor disappearing means the list below
      // it is already showing the saved recipe. The other order leaves a moment in which the
      // editor is gone and the list is stale, which reads as an edit that did nothing.
      await load()
      editing = null
    } catch (error) {
      editFailure = error instanceof ApiError ? error.code : 'request_failed'
    }
  }

  async function remove(recipe: Recipe): Promise<void> {
    try {
      await removeRecipe(recipe.recipe_id)
      if (editing === recipe.recipe_id) editing = null
      await load()
    } catch (error) {
      failure = error instanceof ApiError ? error.code : 'request_failed'
    }
  }

  function openLog(recipe: Recipe): void {
    logging = recipe.recipe_id
    slotId = String(slots[0]?.meal_slot_id ?? '')
    // One portion, as the recipe itself measures one. A weight, never a count: the diary speaks
    // in grams, and this is the figure the cook can check against a scale.
    grams = recipe.portion_g === null ? '' : String(Math.round(recipe.portion_g))
    logFailure = null
  }

  async function logIt(recipe: Recipe): Promise<void> {
    const amount = figure(grams)
    const slot = Number(slotId)
    if (amount === null || !slot) return
    try {
      await logRecipe({ day, meal_slot_id: slot, recipe_id: recipe.recipe_id, grams: amount })
      logging = null
      onlogged?.()
    } catch (error) {
      logFailure = error instanceof ApiError ? error.code : 'request_failed'
    }
  }

  /** Whether every ingredient row carries a weight the server would accept. */
  const allWeighed = $derived(lines.every((line) => figure(line.grams) !== null))

  const slotOptions = $derived(
    slots.map((slot) => ({ value: String(slot.meal_slot_id), label: slot.name })),
  )

  /** Whether the two weights differ enough to be worth showing side by side. */
  function lossShown(recipe: Recipe): boolean {
    return (
      recipe.ingredient_weight_g !== null &&
      recipe.total_weight_g !== null &&
      Math.round(recipe.ingredient_weight_g) !== Math.round(recipe.total_weight_g)
    )
  }
</script>

<Panel title={t('nutrition.recipes')} testid="recipes">
  {#if failure}
    <p class="failure" data-testid="recipes-failure">{t(`error.${failure}`)}</p>
  {/if}

  {#if recipes.length === 0}
    <EmptyState testid="no-recipes" title={t('nutrition.noRecipes')} />
  {:else}
    <ul class="list" data-testid="recipe-list">
      {#each recipes as recipe (recipe.recipe_id)}
        <li data-testid="recipe-{recipe.recipe_id}">
          <div class="head">
            <span class="name">{recipe.name}</span>
            <div class="row">
              <Button onclick={() => openLog(recipe)} data-testid="recipe-log-open-{recipe.recipe_id}">
                {t('nutrition.logPortion')}
              </Button>
              <Button
                variant="quiet"
                onclick={() => openEdit(recipe)}
                data-testid="recipe-edit-{recipe.recipe_id}"
              >
                {t('nutrition.editRecipe')}
              </Button>
              <Button
                variant="quiet"
                onclick={() => remove(recipe)}
                data-testid="recipe-delete-{recipe.recipe_id}"
              >
                {t('nutrition.deleteRecipe')}
              </Button>
            </div>
          </div>

          {#if recipe.kcal === null}
            <!-- Null, not zero: nothing has been entered, which is not an empty dish. -->
            <p class="none" data-testid="recipe-empty-{recipe.recipe_id}">
              {t('nutrition.noIngredients')}
            </p>
          {:else}
            <p class="figures" data-testid="recipe-figures-{recipe.recipe_id}">
              <span data-testid="recipe-per100-{recipe.recipe_id}">
                {t('nutrition.per100g')}: {whole(recipe.kcal_100g ?? 0)} {t('units.kcal')}
              </span>
              <span data-testid="recipe-portion-{recipe.recipe_id}">
                {t('nutrition.perPortion')}:
                {whole((recipe.kcal ?? 0) / recipe.portions)} {t('units.kcal')}
                ({whole(recipe.portion_g ?? 0)} g)
              </span>
            </p>
            {#if lossShown(recipe)}
              <!-- Both weights, because a dish that gained or lost water is not its ingredients. -->
              <p class="weights" data-testid="recipe-weights-{recipe.recipe_id}">
                {t('nutrition.weightIn', { grams: whole(recipe.ingredient_weight_g ?? 0) })}
                ·
                {t('nutrition.weightOut', { grams: whole(recipe.total_weight_g ?? 0) })}
              </p>
            {/if}
          {/if}

          {#if logging === recipe.recipe_id}
            <div class="log" data-testid="recipe-log-form-{recipe.recipe_id}">
              <SelectField
                bind:value={slotId}
                label={t('nutrition.intoMeal')}
                options={slotOptions}
                testid="recipe-log-slot"
              />
              <TextField
                bind:value={grams}
                label={t('nutrition.grams')}
                type="numeric"
                testid="recipe-log-grams"
              />
              <Button
                variant="primary"
                onclick={() => logIt(recipe)}
                disabled={figure(grams) === null}
                data-testid="recipe-log-save"
              >
                {t('nutrition.add')}
              </Button>
              <Button variant="quiet" onclick={() => (logging = null)} data-testid="recipe-log-cancel">
                {t('nutrition.cancel')}
              </Button>
            </div>
            {#if logFailure}
              <p class="failure" data-testid="recipe-log-failure">{t(`error.${logFailure}`)}</p>
            {/if}
          {/if}
        </li>
      {/each}
    </ul>
  {/if}

  {#if editing === null}
    <div class="actions">
      <Button variant="primary" onclick={openNew} data-testid="new-recipe">
        {t('nutrition.newRecipe')}
      </Button>
    </div>
    <p class="note" data-testid="recipes-where-from">{t('nutrition.recipesWhereFrom')}</p>
  {:else}
    <div class="editor" data-testid="recipe-editor">
      <div class="fields">
        <TextField
          bind:value={name}
          label={t('nutrition.recipeName')}
          type="text"
          testid="recipe-name"
        />
        <TextField
          bind:value={portions}
          label={t('nutrition.portions')}
          type="numeric"
          testid="recipe-portions"
        />
        <TextField
          bind:value={finished}
          label={t('nutrition.finishedWeight')}
          type="numeric"
          testid="recipe-weight"
        />
        <TextField
          bind:value={note}
          label={t('nutrition.recipeNote')}
          type="text"
          testid="recipe-note"
        />
      </div>
      <p class="note" data-testid="finished-weight-hint">{t('nutrition.finishedWeightHint')}</p>

      <h4>{t('nutrition.ingredients')}</h4>
      {#if lines.length === 0}
        <p class="none" data-testid="editor-empty">{t('nutrition.noIngredients')}</p>
      {:else}
        <ul class="lines" data-testid="ingredient-lines">
          {#each lines as line, index (index)}
            <li>
              <span class="name">{line.name}</span>
              <TextField
                bind:value={line.grams}
                label={t('nutrition.grams')}
                type="numeric"
                testid="ingredient-grams-{index}"
              />
              <Button
                variant="quiet"
                onclick={() => dropLine(index)}
                data-testid="drop-ingredient-{index}"
              >
                {t('nutrition.remove')}
              </Button>
            </li>
          {/each}
        </ul>
      {/if}

      <div class="search">
        <TextField
          bind:value={query}
          label={t('nutrition.addIngredient')}
          type="text"
          testid="ingredient-search"
        />
        <Button onclick={runSearch} data-testid="ingredient-search-run">
          {t('nutrition.searchAction')}
        </Button>
      </div>
      {#if matches.length > 0}
        <ul class="picks" data-testid="ingredient-matches">
          {#each matches as item (item.food_item_id)}
            <li>
              <button
                type="button"
                onclick={() => addLine(item)}
                data-testid="pick-ingredient-{item.food_item_id}"
              >
                <span>{item.name}</span>
                <span class="brand">{whole(item.kcal_100g)} {t('units.kcal')} / 100 g</span>
              </button>
            </li>
          {/each}
        </ul>
      {/if}

      {#if editFailure}
        <p class="failure" data-testid="recipe-failure">{t(`error.${editFailure}`)}</p>
      {/if}
      <div class="actions">
        <Button
          variant="primary"
          onclick={save}
          disabled={!name.trim() || figure(portions) === null || !allWeighed}
          data-testid="save-recipe"
        >
          {t('nutrition.save')}
        </Button>
        <Button variant="quiet" onclick={() => (editing = null)} data-testid="cancel-recipe">
          {t('nutrition.cancel')}
        </Button>
      </div>
    </div>
  {/if}
</Panel>

<style>
  .list,
  .lines,
  .picks {
    list-style: none;
    margin: 0;
    padding: 0;
  }

  .list > li {
    padding: var(--space-3) 0;
    border-bottom: 1px solid var(--border-subtle);
  }

  .list > li:last-child {
    border-bottom: none;
  }

  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-3);
  }

  .name {
    font-weight: 600;
  }

  .head .row {
    display: flex;
    gap: var(--space-2);
    margin-left: auto;
  }

  .figures {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-4);
    margin: var(--space-1) 0 0;
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    font-variant-numeric: tabular-nums;
  }

  .weights,
  .none,
  .note {
    margin: var(--space-1) 0 0;
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .note {
    margin-top: var(--space-3);
  }

  .log,
  .search {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: var(--space-3);
    margin-top: var(--space-3);
  }

  .editor {
    margin-top: var(--space-3);
    padding-top: var(--space-3);
    border-top: 1px solid var(--border-subtle);
  }

  .fields {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr));
    gap: var(--space-3);
  }

  /*
    A grid, not a flex row. Flex let the weight field take whatever was left, so at 1366 the
    product sat at the far left and its weight at the far right with a hand's width of nothing
    between them, and the name hung below the field's baseline. Three columns put the weight
    beside the name it belongs to, and centring aligns the name with the field rather than with
    the bottom of the field's label.
  */
  /* Capped, so a product and its weight stay near each other on a wide screen. */
  .lines {
    max-width: 44rem;
  }

  .lines > li {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 7rem auto;
    align-items: center;
    gap: var(--space-3);
    padding: var(--space-1) 0;
  }

  .picks {
    max-height: 18rem;
    overflow-y: auto;
    margin-top: var(--space-2);
  }

  .picks button {
    display: grid;
    grid-template-columns: 1fr auto;
    align-items: center;
    gap: var(--space-3);
    width: 100%;
    padding: var(--space-2);
    border: none;
    border-radius: var(--radius);
    background: none;
    color: inherit;
    font: inherit;
    text-align: left;
    cursor: pointer;
  }

  .picks button:hover {
    background: var(--bg-hover);
  }

  .brand {
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .failure {
    margin: var(--space-2) 0 0;
    color: var(--danger);
    font-size: var(--text-sm);
  }

  .actions {
    display: flex;
    gap: var(--space-2);
    margin-top: var(--space-3);
  }

  h4 {
    margin: var(--space-4) 0 0;
    font-size: var(--text-sm);
    color: var(--text-muted);
  }
</style>
