-- 0005_privacy_key.sql - the secret that shifts each route's hidden circle off its ends.
--
-- See docs/adr/0030-the-hidden-circle-is-shifted-by-a-secret.md.
--
-- One row, made with the database (db.initialise) and never replaced. It decides how far, and in
-- which direction, the circle hidden round a route's start or finish is moved away from that
-- point, so the centre a viewer can work out from the visible ends is not the front door.
--
-- It is not a credential: it opens nothing, and the database that holds it already holds every
-- position it protects. It travels in the backup, because a restore that made a new one would
-- give the same home a second, independent centre, and two are worth more to a viewer than one.
-- It is kept out of the plain export (export.KEY_TABLES) and out of `query_sql`
-- (query.HIDDEN_TABLES), because neither has any use for it.

CREATE TABLE privacy_key (
    id          INTEGER     PRIMARY KEY CHECK (id = 1),
    key         BLOB        NOT NULL CHECK (octet_length(key) = 32),
    created_at  TIMESTAMPTZ NOT NULL
);
