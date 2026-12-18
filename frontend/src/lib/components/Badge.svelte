<script lang="ts">
  import type { Snippet } from 'svelte'

  /** A short status label. Never used for an action. */
  let {
    tone = 'neutral',
    children,
  }: {
    tone?: 'neutral' | 'accent' | 'success' | 'warning' | 'danger' | 'info'
    children: Snippet
  } = $props()
</script>

<span class="badge {tone}">{@render children()}</span>

<style>
  .badge {
    display: inline-flex;
    align-items: center;
    padding: 0 var(--space-2);
    height: 20px;
    border: var(--border-width) solid var(--border);
    border-radius: var(--radius);
    background: var(--bg-sunken);
    color: var(--text-muted);
    font-size: var(--text-xs);
    font-weight: var(--weight-strong);
    white-space: nowrap;
  }

  .accent { background: var(--accent-subtle); border-color: var(--accent-border); color: var(--accent); }
  .success { background: var(--success-subtle); border-color: transparent; color: var(--success); }
  .warning { background: var(--warning-subtle); border-color: transparent; color: var(--warning); }
  .danger { background: var(--danger-subtle); border-color: transparent; color: var(--danger); }
  .info { background: var(--info-subtle); border-color: transparent; color: var(--info); }
</style>
