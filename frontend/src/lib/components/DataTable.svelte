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
  }

  /** A row is plain strings, plus an optional `href` that a `link` column turns into an anchor. */
  export type Row = Record<string, string> & { href?: string }

  let {
    columns,
    rows,
    caption = '',
    empty,
  }: {
    columns: Column[]
    rows: Row[]
    caption?: string
    empty?: Snippet
  } = $props()
</script>

<div class="wrap">
  <table>
    {#if caption}<caption class="visually-hidden">{caption}</caption>{/if}
    <thead>
      <tr>
        {#each columns as column (column.key)}
          <th scope="col" class:numeric={column.numeric} style:width={column.width}>
            {column.label}
          </th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each rows as row, index (index)}
        <tr>
          {#each columns as column (column.key)}
            <td class:numeric={column.numeric}>
              {#if column.link && row.href}
                <a href={row.href} use:link>{row[column.key] ?? ''}</a>
              {:else}
                <span class:num={column.numeric}>{row[column.key] ?? ''}</span>
              {/if}
            </td>
          {/each}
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
    background: var(--bg-raised);
    color: var(--text-muted);
    font-size: var(--text-xs);
    font-weight: var(--weight-strong);
    text-transform: uppercase;
    letter-spacing: var(--tracking-wide);
  }

  tbody tr:hover {
    background: var(--bg-hover);
  }

  tbody tr:last-child td {
    border-bottom: none;
  }

  .numeric {
    text-align: right;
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
