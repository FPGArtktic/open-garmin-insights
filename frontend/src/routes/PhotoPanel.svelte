<script lang="ts">
  /**
   * A photograph of a meal, read by the person's own local model, as rows to correct.
   *
   * The model proposes and the person records. Every row -- the food, its weight and its four
   * per-100 g figures -- arrives as an editable guess, can be removed, and can be joined by a
   * food the model missed; nothing reaches the diary until "Save" and then only as estimates to
   * confirm, through the diary's one writer for a guess, all rows together or none.
   *
   * **A row can be matched to one of the person's stored products, by the person and never by
   * the panel.** The model's name is only the first search; nothing is picked until the person
   * picks it, because a wrong match would dress a guess up as a product's measured figures. A
   * matched row sends the product's id and no figures: the server reads them from the product.
   * Its weight is still the model's guess, so it is still saved as an estimate (ADR 0015).
   *
   * Three things this panel does on purpose:
   *
   * **The photograph is reduced here, to 640 pixels on its longer side, before it is sent.** That
   * is the size every model was measured at, so the screen asks exactly what was measured; it is
   * also a fresh JPEG drawn on a canvas, which carries none of the original file's metadata --
   * the place a phone writes where the photograph was taken.
   *
   * **No figure is multiplied here.** The panel shows the model's per-100 g figures and the
   * weight, never a portion's energy worked out in the browser: the diary computes that on the
   * server when the row is saved, as it does for every entry.
   *
   * **The photograph is kept nowhere.** The preview is an object URL released when the panel
   * closes, and the server stores neither the image nor the model's answer.
   */
  import {
    ApiError,
    logEstimates,
    readPhoto,
    searchFood,
    type EstimateIn,
    type FoodItem,
    type PhotoLimits,
    type PhotoRow,
  } from '../lib/api'
  import Button from '../lib/components/Button.svelte'
  import Icon from '../lib/components/Icon.svelte'
  import { formatEditable, formatNumber, getLanguage, parseNumber, t } from '../lib/i18n/index.svelte'

  let {
    day,
    mealSlotId,
    meal,
    onsaved,
    onclose,
  }: {
    /** The day the rows are saved onto: the one the diary is showing. */
    day: string
    mealSlotId: number
    /** The meal's name, for the panel's own heading. */
    meal: string
    /** Called once the rows are stored, so the diary re-reads its totals. */
    onsaved: () => void
    onclose: () => void
  } = $props()

  /** The longer side the photograph is reduced to: the size every model was measured at. */
  const LONGER_SIDE = 640
  const QUALITY = 0.8
  const FIGURES = ['grams', 'kcal_100g', 'protein_100g', 'carbs_100g', 'fat_100g'] as const
  type Figure = (typeof FIGURES)[number]

  /** One row as the person edits it: text in every field, and what the model said, kept. */
  interface Editable {
    key: number
    name: string
    values: Record<Figure, string>
    /** The model's own row, for the basis; `null` for a food the person added. */
    proposed: PhotoRow | null
    /** The stored product the person matched this row to, or `null`: then the figures above count. */
    product: FoodItem | null
    /** The search for a product, while it is open: what is typed, and what it last found. */
    search: { query: string; hits: FoodItem[] | null; failed: boolean } | null
  }

  /** A per-100 g figure: every column but the weight, read from a product once one is matched. */
  type Per100g = Exclude<Figure, 'grams'>

  let phase = $state<'choose' | 'reading' | 'proposal' | 'saving'>('choose')
  let failure = $state<string | null>(null)
  let preview = $state<string | null>(null)
  let model = $state('')
  let limits = $state<PhotoLimits | null>(null)
  let rows = $state<Editable[]>([])
  let nextKey = 0
  let controller: AbortController | null = null

  function text(value: number | null): string {
    return value == null ? '' : formatEditable(value)
  }

  function editable(row: PhotoRow | null): Editable {
    return {
      key: nextKey++,
      name: row?.name ?? '',
      values: {
        grams: text(row?.grams ?? null),
        kcal_100g: text(row?.kcal_100g ?? null),
        protein_100g: text(row?.protein_100g ?? null),
        carbs_100g: text(row?.carbs_100g ?? null),
        fat_100g: text(row?.fat_100g ?? null),
      },
      proposed: row,
      product: null,
      search: null,
    }
  }

  /** The number in a field, or `null` when it holds none. */
  function value(row: Editable, figure: Figure): number | null {
    const parsed = parseNumber(row.values[figure])
    return parsed == null || Number.isNaN(parsed) ? null : parsed
  }

  /** What is wrong with one field, as a translated sentence, or the empty string. */
  function fieldError(row: Editable, figure: Figure): string {
    if (!limits) return ''
    if (row.values[figure].trim() === '') return t('photo.required')
    const number = value(row, figure)
    if (number == null) return t('photo.notANumber')
    const highest =
      figure === 'grams'
        ? limits.grams_max
        : figure === 'kcal_100g'
          ? limits.kcal_100g_max
          : limits.grams_100g_max
    const lowestAllowed = figure !== 'grams'
    if (number > highest || number < 0 || (number === 0 && !lowestAllowed)) {
      return t('photo.outOfRange', { highest: formatEditable(highest) })
    }
    return ''
  }

  function nameError(row: Editable): string {
    if (!limits) return ''
    const name = row.name.trim()
    if (!name) return t('photo.required')
    if (name.length > limits.name_max) return t('photo.tooLong', { max: limits.name_max })
    return ''
  }

  /** Protein, carbohydrate and fat together cannot weigh more than the 100 g they are in. */
  function macrosError(row: Editable): string {
    if (!limits) return ''
    const macros = (['protein_100g', 'carbs_100g', 'fat_100g'] as const).map((f) => value(row, f))
    if (macros.some((m) => m == null)) return ''
    const sum = macros.reduce<number>((total, m) => total + (m ?? 0), 0)
    return sum > limits.grams_100g_max ? t('photo.macrosOver') : ''
  }

  function rowReady(row: Editable): boolean {
    // A matched row's name and figures are the product's, read on the server: only its weight is
    // the person's to correct here.
    if (row.product) return !fieldError(row, 'grams')
    return (
      !nameError(row) && FIGURES.every((figure) => !fieldError(row, figure)) && !macrosError(row)
    )
  }

  const ready = $derived(rows.length > 0 && rows.every(rowReady))
  const waiting = $derived(rows.filter((row) => !rowReady(row)).length)

  function release(): void {
    if (preview) URL.revokeObjectURL(preview)
    preview = null
  }

  /** Draw the photograph at most LONGER_SIDE pixels long, as a fresh JPEG with no metadata. */
  async function shrink(file: File): Promise<Blob> {
    const bitmap = await createImageBitmap(file)
    const scale = Math.min(1, LONGER_SIDE / Math.max(bitmap.width, bitmap.height))
    const canvas = document.createElement('canvas')
    canvas.width = Math.max(1, Math.round(bitmap.width * scale))
    canvas.height = Math.max(1, Math.round(bitmap.height * scale))
    const context = canvas.getContext('2d')
    if (!context) throw new Error('no canvas')
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
    bitmap.close()
    return await new Promise<Blob>((resolve, reject) =>
      canvas.toBlob(
        (blob) => (blob ? resolve(blob) : reject(new Error('no image'))),
        'image/jpeg',
        QUALITY,
      ),
    )
  }

  async function choose(event: Event): Promise<void> {
    const input = event.currentTarget as HTMLInputElement
    const file = input.files?.[0]
    input.value = ''
    if (!file) return
    failure = null
    release()
    let image: Blob
    try {
      image = await shrink(file)
    } catch {
      failure = 'photo_unreadable'
      return
    }
    preview = URL.createObjectURL(image)
    phase = 'reading'
    controller = new AbortController()
    try {
      const proposal = await readPhoto(image, getLanguage(), controller.signal)
      model = proposal.model
      limits = proposal.limits
      rows = proposal.rows.map(editable)
      phase = 'proposal'
    } catch (error) {
      if (controller?.signal.aborted) {
        phase = 'choose'
        release()
      } else {
        failure = error instanceof ApiError ? error.code : 'request_failed'
        phase = 'choose'
      }
    } finally {
      controller = null
    }
  }

  /** Stop waiting. The model may still finish on its own; its answer is simply not used. */
  function cancel(): void {
    controller?.abort()
  }

  function addRow(): void {
    rows = [...rows, editable(null)]
  }

  function removeRow(key: number): void {
    rows = rows.filter((row) => row.key !== key)
  }

  /** Open the search for a product, starting from the row's own name. Nothing is picked here. */
  function openSearch(row: Editable): void {
    row.search = { query: row.name.trim(), hits: null, failed: false }
  }

  async function runSearch(row: Editable): Promise<void> {
    const search = row.search
    if (!search) return
    const text = search.query.trim()
    if (!text) return
    try {
      const hits = await searchFood(text)
      if (row.search === search) row.search = { ...search, hits, failed: false }
    } catch {
      if (row.search === search) row.search = { ...search, hits: null, failed: true }
    }
  }

  function pick(row: Editable, item: FoodItem): void {
    row.product = item
    row.search = null
  }

  /** Back to the model's own figures, which were kept untouched while the product stood in. */
  function unpick(row: Editable): void {
    row.product = null
  }

  function basis(row: Editable): string {
    const said = row.proposed
    const matched = row.product ? ' ' + t('photo.basisMatched', { product: row.product.name }) : ''
    if (!said) return t('photo.basisAdded', { model }) + matched
    const figure = (n: number | null) => (n == null ? '–' : formatEditable(n))
    return (
      t('photo.basis', {
        model,
        name: said.name || '–',
        grams: figure(said.grams),
        kcal: figure(said.kcal_100g),
        protein: figure(said.protein_100g),
        carbs: figure(said.carbs_100g),
        fat: figure(said.fat_100g),
      }) + matched
    )
  }

  const anyMatched = $derived(rows.some((row) => row.product != null))

  async function save(): Promise<void> {
    if (!ready) return
    failure = null
    phase = 'saving'
    const estimates: EstimateIn[] = rows.map((row) =>
      row.product
        ? {
            food_item_id: row.product.food_item_id,
            grams: value(row, 'grams') ?? 0,
            basis: basis(row).slice(0, 500),
          }
        : {
            name: row.name.trim(),
            grams: value(row, 'grams') ?? 0,
            kcal_100g: value(row, 'kcal_100g') ?? 0,
            protein_100g: value(row, 'protein_100g') ?? 0,
            carbs_100g: value(row, 'carbs_100g') ?? 0,
            fat_100g: value(row, 'fat_100g') ?? 0,
            basis: basis(row).slice(0, 500),
          },
    )
    try {
      await logEstimates(day, mealSlotId, estimates)
    } catch (error) {
      failure = error instanceof ApiError ? error.code : 'request_failed'
      phase = 'proposal'
      return
    }
    close()
    onsaved()
  }

  function close(): void {
    controller?.abort()
    release()
    rows = []
    phase = 'choose'
    onclose()
  }

  $effect(() => () => {
    controller?.abort()
    if (preview) URL.revokeObjectURL(preview)
  })
</script>

<div class="photo" data-testid="photo-panel">
  <div class="top">
    <h3>{t('photo.title', { meal })}</h3>
    <Button variant="quiet" onclick={close} aria-label={t('photo.close')} data-testid="photo-close">
      <Icon name="close" />
    </Button>
  </div>

  {#if failure}
    <p class="failure" role="alert" data-testid="photo-failure">{t(`error.${failure}`)}</p>
  {/if}

  {#if phase === 'choose'}
    <p class="note">{t('photo.explain')}</p>
    <label class="pick">
      <span class="visually-hidden">{t('photo.choose')}</span>
      <input
        type="file"
        accept="image/jpeg,image/png,image/webp"
        onchange={choose}
        data-testid="photo-file"
      />
    </label>
  {/if}

  <div class="body">
    {#if preview}
      <img class="preview" src={preview} alt={t('photo.previewAlt')} data-testid="photo-preview" />
    {/if}

    {#if phase === 'reading'}
      <div class="reading" role="status" aria-live="polite" data-testid="photo-reading">
        <p>{t('photo.reading')}</p>
        <Button onclick={cancel} data-testid="photo-cancel">{t('photo.cancel')}</Button>
      </div>
    {/if}

    {#if phase === 'proposal' || phase === 'saving'}
      <div class="proposal">
        <p class="note" data-testid="photo-guess-note">{t('photo.guessNote', { model })}</p>
        {#if !rows.length}
          <p class="note" data-testid="photo-nothing">{t('photo.nothing')}</p>
        {/if}
        <div class="scroll">
          <table data-testid="photo-rows">
            <thead>
              <tr>
                <th scope="col">{t('photo.food')}</th>
                <th scope="col">{t('photo.grams')}</th>
                <th scope="col">{t('photo.kcal100')}</th>
                <th scope="col">{t('photo.protein100')}</th>
                <th scope="col">{t('photo.carbs100')}</th>
                <th scope="col">{t('photo.fat100')}</th>
                <th scope="col"><span class="visually-hidden">{t('photo.remove')}</span></th>
              </tr>
            </thead>
            <tbody>
              {#each rows as row, index (row.key)}
                {@const nameProblem = nameError(row)}
                {@const macros = macrosError(row)}
                <tr data-testid="photo-row-{index}" class:wrong={!rowReady(row)}>
                  <td>
                    {#if row.product}
                      <span class="product" data-testid="photo-product-{index}">
                        {row.product.name}{#if row.product.brand}<span class="brand">
                            {row.product.brand}</span
                          >{/if}
                      </span>
                    {:else}
                      <input
                        class="name"
                        class:invalid={!!nameProblem}
                        bind:value={row.name}
                        aria-label={t('photo.food')}
                        aria-invalid={nameProblem ? 'true' : undefined}
                        title={nameProblem || undefined}
                        data-testid="photo-name-{index}"
                      />
                    {/if}
                  </td>
                  {#each FIGURES as figure (figure)}
                    {@const problem = fieldError(row, figure)}
                    <td>
                      {#if row.product && figure !== 'grams'}
                        <span class="figure-text numeric" data-testid="photo-{figure}-{index}">
                          {formatEditable(row.product[figure as Per100g])}
                        </span>
                      {:else}
                      <input
                        class="figure numeric"
                        class:invalid={!!problem || (!!macros && figure !== 'grams' && figure !== 'kcal_100g')}
                        inputmode="decimal"
                        bind:value={row.values[figure]}
                        aria-label="{t(`photo.${figure}Label`)}: {row.name || t('photo.food')}"
                        aria-invalid={problem ? 'true' : undefined}
                        title={problem || undefined}
                        data-testid="photo-{figure}-{index}"
                      />
                      {/if}
                    </td>
                  {/each}
                  <td>
                    <Button
                      variant="quiet"
                      onclick={() => removeRow(row.key)}
                      aria-label="{t('photo.remove')}: {row.name || t('photo.food')}"
                      data-testid="photo-remove-{index}"
                    >
                      <Icon name="trash" />
                    </Button>
                  </td>
                </tr>
                {#if !rowReady(row)}
                  <tr class="problems">
                    <td colspan="7" data-testid="photo-problems-{index}">
                      {[nameProblem && `${t('photo.food')}: ${nameProblem}`,
                        ...FIGURES.map((f) => {
                          const p = fieldError(row, f)
                          return p && `${t(`photo.${f}Label`)}: ${p}`
                        }),
                        macros]
                        .filter(Boolean)
                        .join(' · ')}
                    </td>
                  </tr>
                {/if}
                <tr class="match">
                  <td colspan="7" data-testid="photo-match-{index}">
                    {#if row.product}
                      <span class="note-inline">{t('photo.matched', { product: row.product.name })}</span>
                      <Button
                        variant="quiet"
                        onclick={() => unpick(row)}
                        data-testid="photo-unmatch-{index}"
                      >
                        {t('photo.unmatch')}
                      </Button>
                    {:else if row.search}
                      {@const search = row.search}
                      <form
                        class="search"
                        onsubmit={(event) => {
                          event.preventDefault()
                          void runSearch(row)
                        }}
                      >
                        <input
                          class="name"
                          bind:value={search.query}
                          aria-label={t('photo.searchLabel')}
                          data-testid="photo-search-{index}"
                        />
                        <Button type="submit" data-testid="photo-search-run-{index}">
                          {t('photo.search')}
                        </Button>
                        <Button
                          variant="quiet"
                          onclick={() => (row.search = null)}
                          data-testid="photo-search-close-{index}"
                        >
                          {t('photo.searchClose')}
                        </Button>
                      </form>
                      {#if search.failed}
                        <p class="failure" role="alert">{t('error.request_failed')}</p>
                      {:else if search.hits && !search.hits.length}
                        <p class="note" data-testid="photo-no-hits-{index}">{t('photo.noHits')}</p>
                      {:else if search.hits}
                        <ul class="hits" aria-label={t('photo.hits')}>
                          {#each search.hits as item, hit (item.food_item_id)}
                            <li>
                              <Button
                                variant="quiet"
                                onclick={() => pick(row, item)}
                                data-testid="photo-hit-{index}-{hit}"
                              >
                                {item.name}{item.brand ? ` (${item.brand})` : ''} ·
                                {t('photo.hitKcal', { kcal: formatNumber(item.kcal_100g) })}
                              </Button>
                            </li>
                          {/each}
                        </ul>
                      {/if}
                    {:else}
                      <Button
                        variant="quiet"
                        onclick={() => openSearch(row)}
                        aria-label="{t('photo.match')}: {row.name || t('photo.food')}"
                        data-testid="photo-match-open-{index}"
                      >
                        {t('photo.match')}
                      </Button>
                    {/if}
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        <div class="row">
          <Button onclick={addRow} data-testid="photo-add">
            <Icon name="plus" />{t('photo.addMissed')}
          </Button>
        </div>
        {#if waiting > 0}
          <p class="note" data-testid="photo-waiting">{t('photo.waiting', { count: waiting })}</p>
        {/if}
        <p class="note">{t('photo.savedAs')}</p>
        {#if anyMatched}
          <p class="note" data-testid="photo-matched-note">{t('photo.savedAsMatched')}</p>
        {/if}
        <div class="row">
          <Button
            variant="primary"
            onclick={save}
            disabled={!ready || phase === 'saving'}
            data-testid="photo-save"
          >
            {t('photo.save', { count: rows.length })}
          </Button>
          <Button variant="quiet" onclick={close} data-testid="photo-discard">{t('photo.discard')}</Button>
        </div>
      </div>
    {/if}
  </div>
</div>

<style>
  /*
    Its width comes from the meal it sits in, never from the table inside it. Without this the
    seven-column table's own width reached up through the panels and widened the page itself: 43
    px of sideways scrolling at 768 px, measured. With it, the table scrolls inside its own box.
  */
  .photo {
    contain: inline-size;
    margin-top: var(--space-3);
    padding-top: var(--space-3);
    border-top: var(--border-width) solid var(--border);
  }

  .top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-3);
  }

  h3 {
    margin: 0;
    font-size: var(--text-base);
    font-weight: var(--weight-strong);
  }

  .note {
    margin: var(--space-2) 0 0;
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .failure {
    margin: var(--space-2) 0 0;
    color: var(--danger);
    font-size: var(--text-sm);
  }

  .pick {
    position: relative;
    display: block;
    margin-top: var(--space-3);
  }

  .body {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    gap: var(--space-4);
    margin-top: var(--space-3);
  }

  .preview {
    max-width: 12rem;
    max-height: 12rem;
    border-radius: var(--radius);
    object-fit: cover;
  }

  .reading {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    align-items: flex-start;
  }

  .reading p {
    margin: 0;
  }

  /* Wide enough that on a narrow screen the photograph moves above the table instead of
     squeezing it: at 768 px a 32rem basis kept them side by side and hid the fat column. */
  .proposal {
    flex: 1 1 38rem;
    min-width: 0;
  }

  /* Positioned, so the hidden column label is clipped with the table rather than escaping it:
     an absolutely placed element is clipped only by a box that contains it. */
  .scroll {
    position: relative;
    overflow-x: auto;
    margin-top: var(--space-2);
  }

  table {
    border-collapse: collapse;
    width: 100%;
  }

  th {
    text-align: left;
    font-size: var(--text-sm);
    font-weight: var(--weight-strong);
    color: var(--text-muted);
    padding: var(--space-1) var(--space-2) var(--space-1) 0;
    vertical-align: bottom;
  }

  td {
    padding: var(--space-1) var(--space-2) var(--space-1) 0;
    vertical-align: middle;
  }

  input.name,
  input.figure {
    box-sizing: border-box;
    min-height: 32px;
    padding: 0 var(--space-2);
    border: var(--border-width) solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--bg-raised);
    color: var(--text);
    font-family: inherit;
    font-size: var(--text-base);
  }

  input.name {
    width: 100%;
    min-width: 10rem;
  }

  input.figure {
    width: 5rem;
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
    text-align: right;
  }

  input.invalid {
    border-color: var(--danger);
  }

  input:focus {
    border-color: var(--accent);
  }

  .product {
    display: inline-flex;
    flex-direction: column;
    min-width: 10rem;
  }

  .brand {
    color: var(--text-muted);
    font-size: var(--text-sm);
  }

  .figure-text {
    display: inline-block;
    width: 5rem;
    padding: 0 var(--space-2);
    text-align: right;
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
  }

  tr.match td {
    padding-top: 0;
    font-size: var(--text-sm);
  }

  .note-inline {
    color: var(--text-muted);
    margin-right: var(--space-2);
  }

  .search {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }

  .search input.name {
    width: auto;
    flex: 1 1 12rem;
  }

  .hits {
    list-style: none;
    margin: var(--space-1) 0 0;
    padding: 0;
  }

  tr.problems td {
    padding-top: 0;
    color: var(--danger);
    font-size: var(--text-sm);
  }

  .row {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin-top: var(--space-3);
  }

  .visually-hidden {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
  }
</style>
