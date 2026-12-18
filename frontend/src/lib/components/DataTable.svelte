<script lang="ts">
  import type { Snippet } from 'svelte'

  /**
   * A dense table. Numeric columns are right-aligned and set in tabular figures so the eye can
   * compare down a column.
   */
  export type Column = {
    key: string
    label: string
    numeric?: boolean
    width?: string
  }

  let {
    columns,
    rows,
    caption = '',
    empty,
  }: {
    columns: Column[]
    rows: Record<string, string>[]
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
              <span class:num={column.numeric}>{row[column.key] ?? ''}</span>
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
    letter-spacing: 0.04em;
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

  .empty {
    padding: var(--space-6);
  }
</style>
