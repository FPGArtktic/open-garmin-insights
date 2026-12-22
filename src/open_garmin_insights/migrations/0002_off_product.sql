-- 0002_off_product.sql - the Open Food Facts catalogue, imported from a dump.
--
-- See docs/adr/0018-the-open-food-facts-dump.md.
--
-- A catalogue, not the user's data: excluded from the backup and the plain export
-- (export.CATALOGUE_TABLES), so a restore leaves it empty and the user imports the dump again.
-- A product chosen from it is copied into food_item, which is what the diary refers to; nothing
-- refers to a row of this table.
--
-- `barcode` is the code reduced to digits and left-padded to 14 (GTIN-14), because the dump
-- writes 0737628064502 where a person scanning the packet types 737628064502. `code` is the
-- code exactly as the dump wrote it.
--
-- **No PRIMARY KEY, on purpose.** Measured on 4.6 M rows: the key makes the file 325 MB
-- instead of 114 MB and the insert twice as slow, to make a barcode lookup 0.29 ms instead of
-- 0.48 ms. One barcode per row is therefore the importer's job (nutrition/off_import.py), which
-- deduplicates every import and is tested for exactly that.

CREATE TABLE off_product (
    barcode             VARCHAR     NOT NULL,
    code                VARCHAR     NOT NULL,
    name                VARCHAR     NOT NULL,
    brand               VARCHAR,
    kcal_100g           DOUBLE      NOT NULL CHECK (kcal_100g >= 0),
    protein_100g        DOUBLE      NOT NULL CHECK (protein_100g >= 0),
    carbs_100g          DOUBLE      NOT NULL CHECK (carbs_100g >= 0),
    fat_100g            DOUBLE      NOT NULL CHECK (fat_100g >= 0),
    sugars_100g         DOUBLE,
    saturated_fat_100g  DOUBLE,
    fiber_100g          DOUBLE,
    salt_100g           DOUBLE,
    imported_at         TIMESTAMPTZ NOT NULL
);
