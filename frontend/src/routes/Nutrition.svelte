<script lang="ts">
  /**
   * The nutrition diary: one day, split into the user's own meals.
   *
   * Every figure on this screen was computed by the server from a stored product and written
   * into the entry at the time. Nothing here multiplies anything: a number the browser worked
   * out would be a number only this screen believes, and the diary's one hard rule is that an
   * energy figure either came from the database or is marked as a guess.
   */
  import Badge from '../lib/components/Badge.svelte'
  import Button from '../lib/components/Button.svelte'
  import EmptyState from '../lib/components/EmptyState.svelte'
  import ErrorState from '../lib/components/ErrorState.svelte'
  import Icon from '../lib/components/Icon.svelte'
  import LoadingState from '../lib/components/LoadingState.svelte'
  import Panel from '../lib/components/Panel.svelte'
  import BalancePanel from './BalancePanel.svelte'
  import PhotoPanel from './PhotoPanel.svelte'
  import RecipePanel from './RecipePanel.svelte'
  import ProgressBar from '../lib/components/ProgressBar.svelte'
  import TextField from '../lib/components/TextField.svelte'
  import {
    catalogueStatus,
    changeEntry,
    copyDiary,
    getAssistantStatus,
    createFood,
    getDiary,
    getMeta,
    getNutritionTargets,
    logFood,
    lookupBarcode,
    logWater,
    recentFood,
    removeEntry,
    removeWater,
    searchCatalogue,
    searchFood,
    searchOpenFoodFacts,
    setNutritionTarget,
    type DiaryDay,
    type DiaryEntry,
    type DiarySlot,
    type FoodItem,
    type NutritionTarget,
    type OffCandidate,
    type UsedFoodItem,
  } from '../lib/api'
  import { formatDate, formatEditable, formatNumber, parseNumber, t } from '../lib/i18n/index.svelte'

  /** Drink sizes offered as one tap each: a glass, a large glass, a bottle. */
  const DRINKS = [250, 330, 500]

  /**
   * The day on screen, or `''` meaning "whichever day the server calls today".
   *
   * The browser's date is deliberately not used. The server resolves today from
   * `Settings.timezone`, and the two disagree for an hour every night on this machine alone --
   * a browser in Warsaw and a setting left at UTC are a day apart between midnight and one in
   * the morning, which would open the diary on an empty tomorrow. There is one notion of the
   * athlete's day in this application and it is the server's; the screen adopts it.
   */
  let day = $state('')
  /** The day the server answered with, which is what `Today` returns to. */
  let serverToday = $state('')
  let data = $state<DiaryDay | null>(null)
  let failure = $state<string | null>(null)
  let reloads = $state(0)

  /** The slot the add panel is open for, or nothing. */
  let addingTo = $state<DiarySlot | null>(null)
  let query = $state('')
  let matches = $state<FoodItem[]>([])
  let recent = $state<UsedFoodItem[]>([])
  let chosen = $state<FoodItem | null>(null)
  let grams = $state('100')
  let addFailure = $state<string | null>(null)

  /**
   * Open Food Facts, which is the one thing on this screen that reaches outside the computer.
   *
   * `offline` is read once with the diary. In offline mode these controls are **hidden** rather
   * than left to fail, as everywhere else in this application, so a person never presses a
   * button whose only possible answer is "not in this mode".
   */
  let offline = $state(false)
  let barcode = $state('')
  let offBusy = $state(false)
  let offFailure = $state<string | null>(null)
  let offMatches = $state<OffCandidate[]>([])
  let offSearched = $state(false)
  /** Where the last barcode was found, when that was anywhere but the user's own products. */
  let foundIn = $state<'catalogue' | 'service' | null>(null)

  /**
   * The imported Open Food Facts catalogue, which is on this computer. When it holds products, a
   * barcode can be looked up and a name searched in it **in offline mode too** -- that is what it
   * is for -- so the barcode box is shown offline as long as there is a catalogue to answer it.
   * The service's own search stays online only.
   */
  let catalogueProducts = $state(0)
  let catalogueMatches = $state<OffCandidate[]>([])
  const barcodeAvailable = $derived(!offline || catalogueProducts > 0)

  let creating = $state(false)
  let newName = $state('')
  let newBrand = $state('')
  let newEan = $state('')
  let newKcal = $state('')
  let newProtein = $state('')
  let newCarbs = $state('')
  let newFat = $state('')

  let targeting = $state(false)
  let targetKcal = $state('')
  let targetProtein = $state('')
  let targetCarbs = $state('')
  let targetFat = $state('')
  let targetWater = $state('')

  /** The entry whose weight is being changed, and the weight typed for it. */
  let editing = $state<number | null>(null)
  let editGrams = $state('')
  let editFailure = $state<string | null>(null)

  let copying = $state(false)
  let copyTo = $state('')
  let copied = $state<number | null>(null)
  /**
   * A refused copy belongs beside the copy panel, not in `failure`.
   *
   * `failure` replaces the whole screen with an error state, which is right when the day itself
   * could not be read and wrong for a refusal the user can correct in the field in front of
   * them: a recoverable mistake would turn the diary into a dead screen.
   */
  let copyFailure = $state<string | null>(null)

  function shift(days: number): void {
    // Arithmetic on a UTC instant, not on a local one: a day stepped across the clock change in
    // March or October would otherwise land on the same date twice or skip one. A diary day is a
    // calendar date and has no hour, so there is nothing for the local offset to be right about.
    const from = day || serverToday
    if (!from) return
    const [year, month, date] = from.split('-').map(Number)
    const moved = new Date(Date.UTC(year ?? 0, (month ?? 1) - 1, (date ?? 1) + days))
    day = moved.toISOString().slice(0, 10)
  }

  $effect(() => {
    const asked = day
    void reloads
    let cancelled = false
    void (async () => {
      failure = null
      try {
        const diary = await getDiary(asked)
        if (cancelled) return
        data = diary
        // The first answer names the athlete's today. Everything after it is a day this screen
        // asked for by name, so `serverToday` is set once and never moves.
        if (!serverToday) serverToday = diary.day
      } catch (error) {
        if (!cancelled) failure = error instanceof Error ? error.message : 'error'
      }
    })()
    return () => {
      cancelled = true
    }
  })

  function reload(): void {
    reloads += 1
  }

  /**
   * Whether a photograph can be read: only by a local model on this computer, so the control is
   * offered only then. Hidden rather than left to fail, as offline mode hides what it cannot do --
   * neither the Claude backend nor a model on another machine is ever sent a photograph.
   */
  let canReadPhotos = $state(false)
  /** The meal the photograph panel is open for, or nothing. */
  let photoFor = $state<number | null>(null)

  $effect(() => {
    let cancelled = false
    getAssistantStatus()
      .then((status) => {
        if (!cancelled) canReadPhotos = status.reads_photographs
      })
      .catch(() => {
        if (!cancelled) canReadPhotos = false
      })
    return () => {
      cancelled = true
    }
  })

  const whole = (value: number) => formatNumber(Math.round(value))
  const oneDecimal = (value: number) => formatNumber(value, 1)

  const target = $derived(data?.target ?? null)
  const totals = $derived(data?.totals ?? null)

  const isToday = $derived(!day || day === serverToday)
  /**
   * The day every write and every heading means. `day` is empty until the first answer arrives,
   * so nothing may send it: an empty date reaches the API as a validation failure, and the
   * heading would render nothing.
   */
  const activeDay = $derived(day || data?.day || '')

  /** How much of a goal is left, or how far past it the day has gone. */
  function remaining(value: number, goal: number | null): string {
    if (goal == null) return ''
    const left = goal - value
    // The unit travels with the figure. `ProgressBar` prints `unit` only when it is drawing the
    // numbers itself, so a written-out figure that drops its unit loses it altogether -- which is
    // what "Left 1,548" said on screen until a screenshot showed it.
    const unit = t('units.kcal')
    return left >= 0
      ? `${t('nutrition.left')} ${whole(left)} ${unit}`
      : `${t('nutrition.over')} ${whole(-left)} ${unit}`
  }

  async function runSearch(): Promise<void> {
    const text = query.trim()
    if (!text) {
      matches = []
      catalogueMatches = []
      return
    }
    // The catalogue is local, like the user's own list, so one press searches both. Its answers
    // are candidates, listed apart: choosing one copies it into the user's products by barcode.
    const [own, listed] = await Promise.all([
      searchFood(text).catch(() => [] as FoodItem[]),
      catalogueProducts > 0
        ? searchCatalogue(text).catch(() => [] as OffCandidate[])
        : Promise.resolve([] as OffCandidate[]),
    ])
    matches = own
    // A product already chosen from the catalogue is one of the user's own now, and listing it
    // twice would offer the same thing under two headings. Compared without leading zeros, the
    // one way the two spellings of a barcode commonly differ.
    const held = new Set(own.map((item) => (item.ean ?? '').replace(/^0+/, '')).filter(Boolean))
    catalogueMatches = listed.filter((candidate) => !held.has(candidate.ean.replace(/^0+/, '')))
  }

  /** Clear whatever the service last said, so a stale answer never sits under a new question. */
  function forgetTheService(): void {
    offFailure = null
    offMatches = []
    offSearched = false
    foundIn = null
  }

  /**
   * One barcode, looked up and stored.
   *
   * The product is then chosen in the panel exactly as a product from the user's own list is,
   * because by this point it *is* one: it was written into `food_item` on the way through. The
   * only thing the screen adds is saying whether asking for it sent anything, which it only
   * does when something was actually sent.
   */
  async function lookUpBarcode(): Promise<void> {
    const code = barcode.trim()
    if (!code || offBusy) return
    offBusy = true
    forgetTheService()
    try {
      const answer = await lookupBarcode(code)
      pick(answer.product)
      // Said only when it was not already one of the user's products: the catalogue and the
      // service are both somewhere the product was copied from, and only the service is outside.
      foundIn = answer.origin === 'database' ? null : answer.origin
      barcode = ''
    } catch (error) {
      offFailure = error instanceof Error ? error.message : 'off_unreachable'
    } finally {
      offBusy = false
    }
  }

  /** A name, searched for in the service. Its own button: never on a keystroke. */
  async function searchTheService(): Promise<void> {
    const text = query.trim()
    if (!text || offBusy) return
    offBusy = true
    forgetTheService()
    try {
      offMatches = await searchOpenFoodFacts(text)
      offSearched = true
    } catch (error) {
      offFailure = error instanceof Error ? error.message : 'off_unreachable'
    } finally {
      offBusy = false
    }
  }

  /**
   * A candidate confirmed: fetched by its barcode, which is what actually stores it.
   *
   * The candidate's own figures are never stored. The search index answers 32-bit values, so
   * 6.8 g of fat arrives as 6.80000019073486, and recording that would pass a rounding
   * artefact off as the manufacturer's figure.
   */
  async function confirmCandidate(candidate: OffCandidate): Promise<void> {
    barcode = candidate.ean
    await lookUpBarcode()
  }

  async function openAdd(slot: DiarySlot): Promise<void> {
    addingTo = slot
    chosen = null
    query = ''
    matches = []
    grams = '100'
    addFailure = null
    creating = false
    barcode = ''
    catalogueMatches = []
    forgetTheService()
    try {
      // Three requests, one round trip. The mode decides whether half of this panel exists at
      // all, so asking for it after the list has arrived would make the controls appear under
      // the reader's hand.
      const [list, meta, catalogue] = await Promise.all([
        recentFood(),
        getMeta(),
        catalogueStatus().catch(() => null),
      ])
      recent = list
      offline = meta.offline
      catalogueProducts = catalogue?.products ?? 0
    } catch {
      recent = []
    }
  }

  function pick(item: FoodItem): void {
    // Forgotten here and set again by `lookUpBarcode` after it picks, so a product chosen from the
    // user's own list never inherits "found in the catalogue" from the lookup before it.
    foundIn = null
    chosen = item
    grams = item.serving_g ? String(item.serving_g) : '100'
  }

  /** Back to the search, forgetting where the product came from with the product itself. */
  function unpick(): void {
    chosen = null
    foundIn = null
  }

  async function add(): Promise<void> {
    const slot = addingTo
    const item = chosen
    const amount = figure(grams)
    if (!slot || !item || !(amount > 0)) return
    addFailure = null
    try {
      await logFood({
        day: activeDay,
        meal_slot_id: slot.meal_slot_id,
        food_item_id: item.food_item_id,
        grams: amount,
      })
      addingTo = null
      reload()
    } catch (error) {
      addFailure = error instanceof Error ? error.message : 'error'
    }
  }

  async function saveProduct(): Promise<void> {
    const kcal = figure(newKcal)
    if (!newName.trim() || !(kcal >= 0)) return
    addFailure = null
    try {
      const item = await createFood({
        name: newName.trim(),
        brand: newBrand.trim() || null,
        // A barcode is optional, but when one is given the server refuses a second product
        // carrying it: the whole point of a barcode is that it names exactly one product.
        ean: newEan.trim() || null,
        kcal_100g: kcal,
        // A macronutrient nobody typed is stored as zero, because the column is `NOT NULL
        // DEFAULT 0` and a packet that lists no fat means no fat. Energy is different: it is the
        // figure the whole diary is built on, and it is on every packet.
        protein_100g: optional(newProtein) ?? 0,
        carbs_100g: optional(newCarbs) ?? 0,
        fat_100g: optional(newFat) ?? 0,
      })
      creating = false
      newName = ''
      newBrand = ''
      newEan = ''
      newKcal = ''
      newProtein = ''
      newCarbs = ''
      newFat = ''
      pick(item)
    } catch (error) {
      addFailure = error instanceof Error ? error.message : 'error'
    }
  }

  function openEdit(entry: DiaryEntry): void {
    editing = entry.food_log_id
    editGrams = String(Math.round(entry.grams))
    editFailure = null
  }

  async function saveEdit(entry: DiaryEntry): Promise<void> {
    const amount = figure(editGrams)
    if (!(amount > 0)) return
    editFailure = null
    try {
      await changeEntry(entry.food_log_id, { grams: amount })
    } catch (error) {
      editFailure = error instanceof Error ? error.message : 'error'
      return
    }
    editing = null
    reload()
  }

  async function drop(entry: DiaryEntry): Promise<void> {
    failure = null
    try {
      await removeEntry(entry.food_log_id)
    } catch (error) {
      failure = error instanceof Error ? error.message : 'error'
      return
    }
    reload()
  }

  async function accept(entry: DiaryEntry): Promise<void> {
    await changeEntry(entry.food_log_id, { confirmed: true })
    reload()
  }

  async function drink(ml: number): Promise<void> {
    await logWater({ day: activeDay, ml })
    reload()
  }

  async function undoDrink(): Promise<void> {
    const last = data?.water.at(-1)
    if (!last) return
    failure = null
    try {
      await removeWater(last.water_log_id)
    } catch (error) {
      failure = error instanceof Error ? error.message : 'error'
      return
    }
    reload()
  }

  /**
   * Open the form on the **everyday** target, which is the row it writes.
   *
   * Not on the target the day uses: on a day with a target of its own (set on the Settings
   * screen) that is a different row, and filling the form from it meant that saving it untouched
   * copied the day's figures over the everyday ones. Filled through `formatEditable`, so a figure
   * is shown as stored -- neither rounded (140.5 g opened as 141) nor grouped ("2,400" would read
   * back as 2.4).
   */
  async function openTarget(): Promise<void> {
    failure = null
    let everyday: NutritionTarget | null
    try {
      everyday = (await getNutritionTargets()).find((row) => row.weekday === -1) ?? null
    } catch (error) {
      failure = error instanceof Error ? error.message : 'error'
      return
    }
    const field = (value: number | null | undefined) => (value == null ? '' : formatEditable(value))
    targetKcal = field(everyday?.kcal)
    targetProtein = field(everyday?.protein_g)
    targetCarbs = field(everyday?.carbs_g)
    targetFat = field(everyday?.fat_g)
    targetWater = field(everyday?.water_ml)
    targeting = true
  }

  /** The shared parse, so this screen and Body weight read a typed comma the same way. */
  const figure = parseNumber

  function optional(value: string): number | null {
    const parsed = figure(value)
    return parsed >= 0 ? parsed : null
  }

  // A button that would return at its own guard is disabled instead. The guards stay: the button
  // is not the only way in, and an empty field is not worth an error message.
  const addAmount = $derived(figure(grams))
  const newProductKcal = $derived(figure(newKcal))
  const targetAmount = $derived(figure(targetKcal))

  async function saveTarget(): Promise<void> {
    const kcal = figure(targetKcal)
    if (!(kcal > 0)) return
    // Whole millilitres: the server takes an integer, and a typed "2500,5" is not worth a refusal.
    const water = optional(targetWater)
    failure = null
    try {
      // The default row, not this weekday's: a goal typed on the diary is the everyday one.
      // Per-weekday overrides are a Settings decision, where the whole week is visible at once.
      await setNutritionTarget({
        weekday: -1,
        kcal,
        protein_g: optional(targetProtein),
        carbs_g: optional(targetCarbs),
        fat_g: optional(targetFat),
        water_ml: water === null ? null : Math.round(water),
      })
      targeting = false
      reload()
    } catch (error) {
      failure = error instanceof Error ? error.message : 'error'
    }
  }

  async function runCopy(): Promise<void> {
    if (!copyTo) return
    copyFailure = null
    try {
      const result = await copyDiary({ source: activeDay, target: copyTo })
      copied = result.copied
      copying = false
    } catch (error) {
      copyFailure = error instanceof Error ? error.message : 'error'
    }
  }
</script>

<div class="screen">
  <header class="day">
    <div class="move">
      <Button onclick={() => shift(-1)} aria-label={t('nutrition.previousDay')} data-testid="day-back">
        <Icon name="chevron-left" />
      </Button>
      <!-- The written date is formatted for the reader; `data-day` is the one a test can use. -->
      <h2 data-testid="diary-day" data-day={activeDay}>
        {activeDay ? formatDate(activeDay, 'long') : ''}
      </h2>
      <Button onclick={() => shift(1)} aria-label={t('nutrition.nextDay')} data-testid="day-forward">
        <Icon name="chevron-right" />
      </Button>
    </div>
    <div class="day-actions">
      {#if !isToday}
        <Button onclick={() => (day = serverToday)} data-testid="day-today">
          {t('nutrition.today')}
        </Button>
      {/if}
      <Button onclick={() => ((copying = !copying), (copied = null), (copyFailure = null))} data-testid="copy-open">
        {t('nutrition.copyDay')}
      </Button>
    </div>
  </header>

  {#if copying}
    <div class="copy" data-testid="copy-panel">
      <TextField bind:value={copyTo} label={t('nutrition.copyTo')} type="text" testid="copy-to" />
      <Button variant="primary" onclick={runCopy} disabled={!copyTo}>{t('nutrition.add')}</Button>
    </div>
    {#if copyFailure}
      <p class="failure" data-testid="copy-failure">{t(`error.${copyFailure}`)}</p>
    {/if}
  {/if}
  {#if copied != null}
    <p class="copied" data-testid="copy-result">{t('nutrition.copied', { count: copied })}</p>
  {/if}

  {#if failure}
    <ErrorState title={t('state.errorTitle')} message={t(`error.${failure}`)} />
  {:else if !data}
    <LoadingState label={t('state.loading')} rows={6} />
  {:else}
    <Panel title={t('nutrition.energy')} testid="diary-totals">
      {#snippet actions()}
        {#if target}
          <!-- Said in words as well as in the tone: colour alone would leave the fact to those
               who can tell the two tones apart. -->
          <Badge tone={target.is_override ? 'info' : 'neutral'}>
            {target.is_override ? t('nutrition.targetWeekday') : t('nutrition.target')}
            {whole(target.kcal)}
            {t('units.kcal')}
          </Badge>
        {/if}
      {/snippet}

      {#if !target}
        <EmptyState testid="no-target" title={t('nutrition.noTarget')} />
        <Button variant="primary" onclick={openTarget} data-testid="set-target">
          {t('nutrition.setTarget')}
        </Button>
      {:else if totals}
        <div class="bars">
          <ProgressBar
            label={t('nutrition.energy')}
            value={totals.kcal}
            target={target.kcal}
            unit={t('units.kcal')}
            figures="{whole(totals.kcal)} / {whole(target.kcal)} {t('units.kcal')} · {remaining(
              totals.kcal,
              target.kcal,
            )}"
          />
          {#each [['protein', totals.protein_g, target.protein_g], ['carbs', totals.carbs_g, target.carbs_g], ['fat', totals.fat_g, target.fat_g]] as const as [key, eaten, goal] (key)}
            <ProgressBar
              label={t(`nutrition.${key}`)}
              value={eaten}
              target={goal ?? 0}
              unit={t('units.g')}
              tone="success"
              figures={goal == null
                ? `${oneDecimal(eaten)} ${t('units.g')}`
                : `${oneDecimal(eaten)} / ${whole(goal)} ${t('units.g')}`}
            />
          {/each}
        </div>
        <Button onclick={openTarget} data-testid="set-target">{t('nutrition.changeTarget')}</Button>
      {/if}

      {#if totals && totals.estimated_kcal > 0}
        <p class="estimate" data-testid="estimated-part">
          {t('nutrition.estimatedPart', { kcal: whole(totals.estimated_kcal) })}
        </p>
      {/if}
      {#if totals && totals.unconfirmed > 0}
        <p class="estimate" data-testid="unconfirmed-count">
          {t('nutrition.unconfirmedEntries', { count: totals.unconfirmed })}
        </p>
      {/if}
    </Panel>

    {#if targeting}
      <Panel title={t('nutrition.setTarget')} testid="target-form">
        {#if target?.is_override}
          <p class="note" data-testid="target-form-everyday">{t('nutrition.targetFormEveryday')}</p>
        {/if}
        <div class="fields">
          <TextField bind:value={targetKcal} label={t('nutrition.energy')} type="numeric" suffix={t('units.kcal')} testid="target-kcal" />
          <TextField bind:value={targetProtein} label={t('nutrition.protein')} type="numeric" suffix={t('units.g')} testid="target-protein" />
          <TextField bind:value={targetCarbs} label={t('nutrition.carbs')} type="numeric" suffix={t('units.g')} testid="target-carbs" />
          <TextField bind:value={targetFat} label={t('nutrition.fat')} type="numeric" suffix={t('units.g')} testid="target-fat" />
          <TextField bind:value={targetWater} label={t('nutrition.water')} type="numeric" suffix={t('units.ml')} testid="target-water" />
        </div>
        <div class="row">
          <Button variant="primary" onclick={saveTarget} disabled={!(targetAmount > 0)} data-testid="target-save">{t('nutrition.save')}</Button>
          <Button variant="quiet" onclick={() => (targeting = false)}>{t('nutrition.cancel')}</Button>
        </div>
      </Panel>
    {/if}

    {#each data.slots as slot (slot.meal_slot_id)}
      <Panel title={slot.name} testid="meal-{slot.meal_slot_id}">
        {#snippet actions()}
          <Badge>{whole(slot.totals.kcal)} {t('units.kcal')}</Badge>
        {/snippet}

        {#if !slot.entries.length}
          <EmptyState testid="empty-meal-{slot.meal_slot_id}" title={t('nutrition.emptyMeal')} />
        {:else}
          <ul class="entries">
            {#each slot.entries as entry (entry.food_log_id)}
              <li data-testid="entry-{entry.food_log_id}">
                <span class="name">
                  {entry.name}
                  {#if entry.estimated}<Badge tone="warning">{t('nutrition.estimated')}</Badge>{/if}
                  {#if !entry.confirmed}<Badge tone="info">{t('nutrition.toConfirm')}</Badge>{/if}
                </span>
                {#if editing === entry.food_log_id}
                  <span class="grams editing">
                    <TextField
                      bind:value={editGrams}
                      label={t('nutrition.grams')}
                      type="numeric"
                      suffix={t('units.g')}
                      testid="edit-grams-{entry.food_log_id}"
                      error={editFailure ? t(`error.${editFailure}`) : ''}
                    />
                    <Button
                      variant="primary"
                      onclick={() => saveEdit(entry)}
                      disabled={!(figure(editGrams) > 0)}
                      aria-label={t('nutrition.save')}
                      data-testid="edit-save-{entry.food_log_id}"
                    >
                      <Icon name="check" />
                    </Button>
                    <Button
                      variant="quiet"
                      onclick={() => (editing = null)}
                      aria-label={t('nutrition.cancel')}
                      data-testid="edit-cancel-{entry.food_log_id}"
                    >
                      <Icon name="close" />
                    </Button>
                  </span>
                {:else if entry.food_item_id == null && entry.recipe_id == null}
                  <!--
                    An estimate has neither a product nor a recipe to read, so there is nothing
                    to recompute a new weight from and the server refuses one. Offering the
                    control and then refusing it would be worse than not offering it at all.

                    A **recipe** entry is a different case and this condition used to get it
                    wrong: it has no `food_item_id` either, so until recipes existed the test
                    was the same test. A recipe can say what a different weight holds, so its
                    weight is editable; only a recipe since deleted cannot, and that one is
                    refused by the server with a sentence of its own, because nothing the
                    browser holds can know it.
                  -->
                  <span class="grams numeric">{whole(entry.grams)} {t('units.g')}</span>
                {:else}
                  <button
                    type="button"
                    class="grams numeric editable"
                    onclick={() => openEdit(entry)}
                    aria-label="{t('nutrition.changeGrams')}: {entry.name}"
                    data-testid="edit-{entry.food_log_id}"
                  >
                    {whole(entry.grams)} {t('units.g')}
                  </button>
                {/if}
                <span class="kcal numeric">{whole(entry.kcal)} {t('units.kcal')}</span>
                <!--
                  Labelled, because three bare numbers side by side are unreadable: "55.8 · 0.0 ·
                  6.5" could be any order, and the order differs by country. One letter each, from
                  the language file, so Polish reads B/W/T.
                -->
                <span class="macros numeric">
                  {#each [['proteinShort', entry.protein_g], ['carbsShort', entry.carbs_g], ['fatShort', entry.fat_g]] as const as [key, value], index (key)}
                    {#if index > 0}<span class="sep">·</span>{/if}<span class="macro"
                      ><span class="tag">{t(`nutrition.${key}`)}</span>{oneDecimal(value)}</span
                    >
                  {/each}
                </span>
                <span class="row">
                  {#if !entry.confirmed}
                    <Button variant="quiet" onclick={() => accept(entry)} data-testid="confirm-{entry.food_log_id}">
                      {t('nutrition.confirm')}
                    </Button>
                  {/if}
                  <Button
                    variant="quiet"
                    onclick={() => drop(entry)}
                    aria-label="{t('nutrition.remove')}: {entry.name}"
                    data-testid="remove-{entry.food_log_id}"
                  >
                    <Icon name="trash" />
                  </Button>
                </span>
              </li>
            {/each}
          </ul>
        {/if}

        <div class="row">
          <Button onclick={() => openAdd(slot)} data-testid="add-to-{slot.meal_slot_id}">
            {t('nutrition.addTo', { meal: slot.name })}
          </Button>
          {#if canReadPhotos}
            <Button
              onclick={() => (photoFor = slot.meal_slot_id)}
              aria-label="{t('nutrition.fromPhoto')}: {slot.name}"
              data-testid="photo-to-{slot.meal_slot_id}"
            >
              {t('nutrition.fromPhoto')}
            </Button>
          {/if}
        </div>

        {#if photoFor === slot.meal_slot_id}
          <PhotoPanel
            day={data.day}
            mealSlotId={slot.meal_slot_id}
            meal={slot.name}
            onsaved={reload}
            onclose={() => (photoFor = null)}
          />
        {/if}

        {#if addingTo?.meal_slot_id === slot.meal_slot_id}
          <div class="add" data-testid="add-panel">
            {#if addFailure}
              <p class="failure" data-testid="add-failure">{t(`error.${addFailure}`)}</p>
            {/if}

            {#if chosen}
              <div class="chosen">
                <span class="name">{chosen.name}</span>
                <TextField bind:value={grams} label={t('nutrition.grams')} type="numeric" suffix={t('units.g')} testid="add-grams" />
                <Button variant="primary" onclick={add} disabled={!(addAmount > 0)} data-testid="add-confirm">{t('nutrition.add')}</Button>
                <Button variant="quiet" onclick={unpick}>{t('nutrition.cancel')}</Button>
              </div>
              <!--
                Here and not under the barcode box: a looked-up product is chosen at once, and the
                chosen product replaces the whole search area. Under the box, "fetched from Open
                Food Facts" was never on screen at all, which a browser test found only once the
                catalogue gave it a lookup it could press without reaching the service.
              -->
              {#if foundIn === 'service'}
                <p class="none" data-testid="off-fetched">{t('nutrition.offFetched')}</p>
              {:else if foundIn === 'catalogue'}
                <p class="none" data-testid="catalogue-found">{t('nutrition.catalogueFound')}</p>
              {/if}
              {#if foundIn}
                <p class="none" data-testid="off-attribution">{t('nutrition.offAttribution')}</p>
              {/if}
            {:else if creating}
              <div class="fields">
                <TextField bind:value={newName} label={t('nutrition.productName')} testid="new-name" />
                <TextField bind:value={newBrand} label={t('nutrition.brand')} testid="new-brand" />
                <TextField
                  bind:value={newEan}
                  label={t('nutrition.ean')}
                  hint={t('nutrition.eanHint')}
                  type="numeric"
                  testid="new-ean"
                />
                <TextField bind:value={newKcal} label="{t('nutrition.energy')} / 100 g" type="numeric" suffix={t('units.kcal')} testid="new-kcal" />
                <TextField bind:value={newProtein} label="{t('nutrition.protein')} / 100 g" type="numeric" suffix={t('units.g')} testid="new-protein" />
                <TextField bind:value={newCarbs} label="{t('nutrition.carbs')} / 100 g" type="numeric" suffix={t('units.g')} testid="new-carbs" />
                <TextField bind:value={newFat} label="{t('nutrition.fat')} / 100 g" type="numeric" suffix={t('units.g')} testid="new-fat" />
              </div>
              <!--
                The three macronutrient columns are `NOT NULL DEFAULT 0`, so a blank field is
                stored as a zero and then printed as "0.0" beside every portion of this product
                for ever. That is a figure nobody measured, so the screen says what will happen
                before it happens rather than afterwards.
              -->
              <p class="note" data-testid="blank-is-zero">{t('nutrition.blankIsZero')}</p>
              <div class="row">
                <Button variant="primary" onclick={saveProduct} disabled={!newName.trim() || !(newProductKcal >= 0)} data-testid="new-save">{t('nutrition.save')}</Button>
                <Button variant="quiet" onclick={() => (creating = false)}>{t('nutrition.cancel')}</Button>
              </div>
            {:else}
              <TextField
                bind:value={query}
                label={catalogueProducts > 0 ? t('nutrition.searchWithCatalogue') : t('nutrition.search')}
                placeholder={t('nutrition.searchPlaceholder')}
                type="search"
                testid="food-search"
              />
              <div class="row">
                <Button onclick={runSearch} data-testid="search-run">{t('nutrition.searchAction')}</Button>
                {#if !offline}
                  <!-- Its own button, never a keystroke: ten searches a minute, and the service
                       asks in as many words that it not be used as you type. -->
                  <Button onclick={searchTheService} disabled={offBusy || !query.trim()} data-testid="off-search">
                    {t('nutrition.offSearch')}
                  </Button>
                {/if}
                <Button variant="quiet" onclick={() => (creating = true)} data-testid="new-product">
                  {t('nutrition.newProduct')}
                </Button>
              </div>

              {#if barcodeAvailable}
                <div class="barcode" data-testid="barcode-row">
                  <TextField
                    bind:value={barcode}
                    label={t('nutrition.barcode')}
                    placeholder={t('nutrition.barcodePlaceholder')}
                    testid="barcode"
                  />
                  <Button onclick={lookUpBarcode} disabled={offBusy || !barcode.trim()} data-testid="barcode-look-up">
                    {t('nutrition.lookUp')}
                  </Button>
                </div>
                {#if offBusy}
                  <p class="none" data-testid="off-busy">
                    {offline ? t('nutrition.lookingUp') : t('nutrition.offAsking')}
                  </p>
                {/if}
                {#if offFailure}
                  <p class="failure" data-testid="off-failure">{t(`error.${offFailure}`)}</p>
                {/if}
                {#if offSearched && !offMatches.length}
                  <p class="none" data-testid="off-no-matches">{t('nutrition.offNoMatches')}</p>
                {/if}
                {#if offMatches.length}
                  <h4>{t('nutrition.offResults')}</h4>
                  <ul class="picks" data-testid="off-results">
                    {#each offMatches as candidate (candidate.ean)}
                      <li>
                        <button
                          type="button"
                          onclick={() => confirmCandidate(candidate)}
                          disabled={offBusy}
                          data-testid="off-pick-{candidate.ean}"
                        >
                          <span class="name">{candidate.name}</span>
                          <span class="brand">
                            {[candidate.brand, candidate.quantity].filter(Boolean).join(' · ')}
                          </span>
                          <span class="numeric">
                            <!-- The index's own figure, shown to tell two products apart and
                                 never stored: confirming fetches the product itself. -->
                            {#if candidate.complete && candidate.kcal_100g !== null}
                              {whole(candidate.kcal_100g)} {t('units.kcal')} / 100 g
                            {:else}
                              {t('nutrition.offIncomplete')}
                            {/if}
                          </span>
                        </button>
                      </li>
                    {/each}
                  </ul>
                {/if}
              {/if}

              {#if catalogueMatches.length}
                <h4>{t('nutrition.catalogueResults')}</h4>
                <ul class="picks" data-testid="catalogue-results">
                  {#each catalogueMatches as candidate (candidate.ean)}
                    <li>
                      <button
                        type="button"
                        onclick={() => confirmCandidate(candidate)}
                        disabled={offBusy}
                        data-testid="catalogue-pick-{candidate.ean}"
                      >
                        <span class="name">{candidate.name}</span>
                        <span class="brand">{candidate.brand ?? ''}</span>
                        <span class="numeric">
                          {#if candidate.kcal_100g !== null}
                            {whole(candidate.kcal_100g)} {t('units.kcal')} / 100 g
                          {/if}
                        </span>
                      </button>
                    </li>
                  {/each}
                </ul>
              {/if}

              {#if offMatches.length || catalogueMatches.length}
                <!-- The licence's condition for using the data, in words: no logo, no branding. -->
                <p class="none" data-testid="off-attribution">{t('nutrition.offAttribution')}</p>
              {/if}

              {#if query.trim() && !matches.length && !catalogueMatches.length}
                <p class="none" data-testid="no-matches">{t('nutrition.noMatches')}</p>
              {/if}

              {#if matches.length}
                <ul class="picks" data-testid="search-results">
                  {#each matches as item (item.food_item_id)}
                    <li>
                      <button type="button" onclick={() => pick(item)} data-testid="pick-{item.food_item_id}">
                        <span class="name">{item.name}</span>
                        {#if item.brand}<span class="brand">{item.brand}</span>{/if}
                        <span class="numeric">{whole(item.kcal_100g)} {t('units.kcal')} / 100 g</span>
                      </button>
                    </li>
                  {/each}
                </ul>
              {:else if recent.length}
                <h4>{t('nutrition.recentlyUsed')}</h4>
                <ul class="picks" data-testid="recent-list">
                  {#each recent as item (item.food_item_id)}
                    <li>
                      <button type="button" onclick={() => pick(item)} data-testid="pick-{item.food_item_id}">
                        <span class="name">{item.name}</span>
                        <span class="brand">{t('nutrition.usedTimes', { count: item.uses })}</span>
                        <span class="numeric">{whole(item.kcal_100g)} {t('units.kcal')} / 100 g</span>
                      </button>
                    </li>
                  {/each}
                </ul>
              {:else if !query.trim()}
                <p class="none" data-testid="no-products">{t('nutrition.nothingYet')}</p>
              {/if}

              <p class="none">
                {offline
                  ? catalogueProducts > 0
                    ? t('nutrition.whereFromOfflineCatalogue')
                    : t('nutrition.whereFromOffline')
                  : t('nutrition.whereFrom')}
              </p>
            {/if}
          </div>
        {/if}
      </Panel>
    {/each}

    <Panel title={t('nutrition.water')} testid="water">
      {#snippet actions()}
        <Badge>
          {formatNumber(data?.water_ml ?? 0)} {t('units.ml')}{#if target?.water_ml}
            &nbsp;/ {formatNumber(target.water_ml)} {t('units.ml')}{/if}
        </Badge>
      {/snippet}

      {#if target?.water_ml}
        <ProgressBar
          label={t('nutrition.water')}
          value={data.water_ml}
          target={target.water_ml}
          unit={t('units.ml')}
          figures="{formatNumber(data.water_ml)} / {formatNumber(target.water_ml)} {t('units.ml')}"
        />
      {/if}
      <div class="row">
        {#each DRINKS as ml (ml)}
          <Button onclick={() => drink(ml)} data-testid="drink-{ml}">
            {t('nutrition.addWater', { amount: `${formatNumber(ml)} ${t('units.ml')}` })}
          </Button>
        {/each}
        {#if data.water.length}
          <Button variant="quiet" onclick={undoDrink} data-testid="undo-drink">
            {t('nutrition.undoDrink')}
          </Button>
        {:else}
          <span class="none">{t('nutrition.noWater')}</span>
        {/if}
      </div>
    </Panel>

    <!-- Below the meals and the water, not between the day's energy and the meals: the diary
         is for writing down, and a week-long table above the first meal slot pushed it below
         the fold of a 1366x768 screen. -->
    <BalancePanel day={data.day} version={reloads} />
  {/if}

  <RecipePanel day={activeDay} slots={data?.slots ?? []} onlogged={reload} />
</div>

<style>
  .screen {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }

  .day {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-3);
  }

  .move {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }

  .move h2 {
    margin: 0;
    font-size: var(--text-lg);
    min-width: 16ch;
    text-align: center;
  }

  .day-actions,
  .row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }

  .copy {
    display: flex;
    align-items: flex-end;
    gap: var(--space-2);
  }

  .copied,
  .estimate,
  .none,
  .failure {
    margin: var(--space-2) 0 0;
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .failure {
    color: var(--danger);
  }

  .bars {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
    margin-bottom: var(--space-3);
  }

  .fields {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr));
    gap: var(--space-3);
    margin-bottom: var(--space-3);
  }

  /*
    The list is the grid and every row borrows its tracks with `subgrid`, so the weight, the
    energy and the three macronutrients line up down a whole meal. With the grid on each `li`
    instead, every row sized its own columns: an entry still waiting to be confirmed carries an
    extra button, which widened that row's action column and shifted its figures left, so no two
    rows agreed on where a column was. Tabular figures are pointless if the columns move.
  */
  .entries {
    list-style: none;
    margin: 0 0 var(--space-3);
    padding: 0;
    display: grid;
    grid-template-columns: 1fr auto auto auto auto;
    column-gap: var(--space-3);
  }

  .entries li {
    display: grid;
    grid-template-columns: subgrid;
    grid-column: 1 / -1;
    align-items: center;
    column-gap: var(--space-3);
    padding: var(--space-2) 0;
    border-bottom: 1px solid var(--border-subtle);
  }

  .entries li:last-child {
    border-bottom: none;
  }

  .name {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    min-width: 0;
  }

  .numeric {
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
    font-size: var(--text-sm);
    white-space: nowrap;
  }

  .tag {
    color: var(--text-subtle);
    margin-right: var(--space-1);
  }

  .sep {
    color: var(--text-subtle);
    margin: 0 var(--space-1);
  }

  .macros {
    color: var(--text-muted);
  }

  .note {
    margin: var(--space-2) 0 0;
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  .editing {
    display: flex;
    align-items: flex-end;
    gap: var(--space-2);
  }

  .editable {
    background: none;
    border: 1px solid transparent;
    border-radius: var(--radius);
    padding: var(--space-1) var(--space-2);
    color: inherit;
    font: inherit;
    cursor: pointer;
  }

  .editable:hover {
    border-color: var(--border);
    background: var(--bg-hover);
  }

  .add {
    margin-top: var(--space-3);
    padding-top: var(--space-3);
    border-top: 1px solid var(--border-subtle);
  }

  .chosen {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: var(--space-3);
  }

  /* The field takes the width and the button sits beside it at the field's own baseline, so
     the label above the field does not push the button out of line with it. */
  .barcode {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: var(--space-2);
    align-items: end;
    max-width: 28rem;
    /* Separated from the button row above it, which belongs to the search field and not to
       this one. Without it the barcode label reads as a caption under those buttons. */
    margin-top: var(--space-3);
  }

  .picks {
    list-style: none;
    margin: var(--space-2) 0 0;
    padding: 0;
    max-height: 18rem;
    overflow-y: auto;
  }

  .picks button {
    display: grid;
    grid-template-columns: 1fr auto auto;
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

  h4 {
    margin: var(--space-3) 0 0;
    font-size: var(--text-sm);
    color: var(--text-muted);
  }

  @media (max-width: 48rem) {
    /*
      Five columns do not fit here, and leaving the grid to wrap them put the energy alone under
      the name and the buttons under the macronutrients — four ragged lines per entry. A flex row
      reads instead as what it is: the name on a line of its own, the three figures together on
      the next, and the actions pushed to the end of it.
    */
    .entries {
      display: block;
    }

    .entries li {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      column-gap: var(--space-3);
      row-gap: var(--space-1);
    }

    .entries li .name {
      flex: 1 1 100%;
    }

    .entries li .row {
      margin-left: auto;
    }
  }
</style>
