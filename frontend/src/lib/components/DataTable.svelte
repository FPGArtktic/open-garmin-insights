<script lang="ts">
  import type { Snippet } from 'svelte'

  import { link } from '../router.svelte'

  /**
   * A dense table. Numeric columns are right-aligned and set in tabular figures so the eye can
   * compare down a column.
   */
  export type Column = {
    key: string
    label: string
    numeric?: boolean
    width?: string
    /** Renders this cell as a link to the row's `href`, so a row can be opened from the keyboard. */
    link?: boolean
    /**
     * A row key whose value, when it has one, is drawn as a muted second line under the cell.
     *
     * For a fact that qualifies the cell above it rather than standing on its own: a backup kept
     * somewhere other than the folder named at the top of the screen. A column of its own would
     * be empty on nearly every row and would cost width this table has not got -- at 1366 px the
     * backup table already fills its box.
     */
    sub?: string
    /**
     * Lets this column's heading break onto a second line, which it does only when the table is
     * short of width; with room to spare it stays on one. For a long heading over short figures:
     * in Polish, "Tempo / prędkość" is the widest heading of the activity list, and at 1280 px it
     * alone pushed the table 11 px past its box once the list gained a type column.
     */
    wrapHeading?: boolean
    /**
     * Lets this column's cells break onto several lines. For a sentence in a table of figures --
     * the reason a set or a pool length was flagged -- which kept on one line pushed the sets
     * table 23 px past the page at 1280 px.
     */
    wrap?: boolean
  }

  /** A row is plain strings, plus an optional `href` that a `link` column turns into an anchor. */
  export type Row = Record<string, string> & { href?: string }

  let {
    columns,
    rows,
    caption = '',
    empty,
    actions,
    actionsLabel = '',
    marked = [],
    markedLabel = '',
  }: {
    columns: Column[]
    rows: Row[]
    caption?: string
    empty?: Snippet
    /**
     * An extra last column, rendered per row. For a table whose rows are *acted on* rather than
     * opened: a backup to inspect, a diary entry to remove. A row that merely opens a screen
     * uses a `link` column instead, which is one control rather than two.
     */
    actions?: Snippet<[Row]>
    /**
     * The header of that column. Pass one: a header cell with nothing in it is announced as
     * blank, and the caption does not say what the column is for.
     */
    actionsLabel?: string
    /**
     * Positions of rows to mark: the laps a selection on a chart touches. A colour alone says
     * nothing to a screen reader, so a marked row also carries `markedLabel` as hidden text.
     */
    marked?: number[]
    markedLabel?: string
  } = $props()

  const markedRows = $derived(new Set(marked))
</script>

<div class="wrap">
  <table>
    {#if caption}<caption class="visually-hidden">{caption}</caption>{/if}
    <thead>
      <tr>
        {#each columns as column (column.key)}
          <th
            scope="col"
            class:numeric={column.numeric}
            class:wraps={column.wrapHeading}
            style:width={column.width}
          >
            {column.label}
          </th>
        {/each}
        {#if actions}
          <th scope="col" class="actions">{actionsLabel}</th>
        {/if}
      </tr>
    </thead>
    <tbody>
      {#each rows as row, index (index)}
        {@const isMarked = markedRows.has(index)}
        <tr class:marked={isMarked} data-marked={isMarked ? 'true' : undefined}>
          {#each columns as column, position (column.key)}
            <td class:numeric={column.numeric} class:wraps={column.wrap}>
              {#if isMarked && position === 0 && markedLabel}
                <span class="visually-hidden">{markedLabel}:</span>
              {/if}
              {#if column.link && row.href}
                <a href={row.href} use:link>{row[column.key] ?? ''}</a>
              {:else}
                <span class:num={column.numeric}>{row[column.key] ?? ''}</span>
              {/if}
              {#if column.sub && row[column.sub]}
                <span class="sub">{row[column.sub]}</span>
              {/if}
            </td>
          {/each}
          {#if actions}
            <td class="actions">{@render actions(row)}</td>
          {/if}
        </tr>
      {/each}
    </tbody>
  </table>
  {#if rows.length === 0 && empty}
    <div class="empty">{@render empty()}</div>
  {/if}
</div>

<style>
  .wrap {
    width: 100%;
    overflow-x: auto;
  }

  /* The action column stays put while the rest of the table scrolls sideways.
     Without this, a long cell (a 46-character backup filename, say) pushes the actions past
     the right edge on a narrow screen: measured at 768 px the restore button ran from x=747
     to x=836, so 68 of its 89 pixels sat outside the viewport with nothing on screen to say a
     scrollbar existed. A row's only way to act on itself must not be the first thing to go. */
  .actions {
    width: 1%;
    text-align: right;
    position: sticky;
    right: 0;
    z-index: 1;
    background: var(--bg-raised);
  }

  /* `border-collapse: collapse` gives the collapsed border to the table, which scrolls, so a
     `border-left` on a sticky cell is simply not drawn: measured, the pinned column had no edge
     at all and the cell beneath it was cut mid-word, which reads as a rendering fault rather
     than as one column sliding under another. A hairline of its own stays with the cell. */
  .actions::before {
    content: '';
    position: absolute;
    inset: 0 auto 0 0;
    width: var(--border-width);
    background: var(--border);
  }

  th.actions {
    /* `th` is already sticky to the top; this corner is sticky in both axes and must paint
       above both the column headers and the body's own sticky cells. */
    z-index: 3;
  }

  tbody tr:hover .actions {
    background: var(--bg-hover);
  }

  table {
    width: 100%;
    border-collapse: collapse;
    font-size: var(--text-base);
  }

  th,
  td {
    padding: var(--space-2) var(--space-3);
    text-align: left;
    border-bottom: var(--border-width) solid var(--border);
    white-space: nowrap;
  }

  th {
    position: sticky;
    top: 0;
    z-index: 2;
    background: var(--bg-raised);
    color: var(--text-muted);
    font-size: var(--text-xs);
    font-weight: var(--weight-strong);
    text-transform: uppercase;
    letter-spacing: var(--tracking-wide);
  }

  th.wraps,
  td.wraps {
    white-space: normal;
  }

  td.wraps {
    min-width: var(--cell-prose-min);
  }

  tbody tr:hover {
    background: var(--bg-hover);
  }

  tbody tr:last-child td {
    border-bottom: none;
  }

  /* The bar on the left is what marks the row; the wash only helps it stand out. */
  tbody tr.marked {
    background: var(--accent-subtle);
  }

  tbody tr.marked td:first-child {
    box-shadow: inset var(--space-1) 0 0 var(--accent);
  }

  .numeric {
    text-align: right;
  }

  .sub {
    display: block;
    color: var(--text-muted);
    font-size: var(--text-xs);
  }

  td a {
    color: var(--text);
    text-decoration: none;
    border-bottom: var(--border-width) solid var(--border-strong);
  }

  td a:hover {
    color: var(--accent);
    border-bottom-color: var(--accent);
  }

  .empty {
    padding: var(--space-6);
  }
</style>
