# 0003. No foreign keys in the schema

Status: Accepted

Date: 2026-12-18

## Context

The schema has obvious parent-child relationships: `activity_lap` belongs to an
`activity`, `food_log` points at a `food_item` or a `recipe`, `recipe_ingredient`
at a `recipe`. Foreign keys were written into the first migration as a matter of
course.

They made ordinary writes impossible.

DuckDB rewrites an `UPDATE` of a row that a foreign key references as a delete
followed by an insert, and then refuses it because the delete would orphan the
children. Since every write in this application is an idempotent upsert
(`INSERT ... ON CONFLICT DO UPDATE`), so that a re-sync or a re-upload changes
nothing, this is not an edge case. It is the normal path.

Reproduced on DuckDB 2.0.1, each failing with the constraints in place and
passing without them:

| Operation | With foreign keys |
|---|---|
| Re-sync an activity that has laps | refused |
| Rename a product that appears in the diary | refused |
| Reorder a meal slot used by a diary entry | refused |

## Decision

Declare no `FOREIGN KEY` constraints. Enforce referential integrity in the code
that writes, and document the relationships here and in
[database.md](../dev/database.md).

The migration keeps its primary keys, unique indexes and `CHECK` constraints:
only the foreign keys are gone. The `CHECK` constraints carry real weight — a
`food_log` row with neither a `food_item_id` nor a `recipe_id` must be
`estimated` and must carry an `estimate_basis` — and they are unaffected.

## Consequences

- A bug in the writing code can orphan a child row; the database will not catch
  it. The tests must, which is why FIT import and deduplication, sync
  idempotency and nutrition totals are all required coverage.
- Deleting a parent does not cascade. Every delete path removes children
  explicitly, in one transaction.
- This was decided before any release, so no user database contains the
  constraints and no migration is needed to remove them.
- If DuckDB changes how it applies an update to a referenced row, this can be
  revisited — with a new ADR, not by editing this one.
