-- Fix candidate: trigram indexes for Medusa's store `q` search (ILIKE '%term%' on these columns).
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE INDEX IF NOT EXISTS product_title_trgm ON product USING gin (title gin_trgm_ops);
CREATE INDEX IF NOT EXISTS product_subtitle_trgm ON product USING gin (subtitle gin_trgm_ops);
CREATE INDEX IF NOT EXISTS product_description_trgm ON product USING gin (description gin_trgm_ops);
CREATE INDEX IF NOT EXISTS variant_title_trgm ON product_variant USING gin (title gin_trgm_ops);
CREATE INDEX IF NOT EXISTS variant_sku_trgm ON product_variant USING gin (sku gin_trgm_ops);
CREATE INDEX IF NOT EXISTS variant_barcode_trgm ON product_variant USING gin (barcode gin_trgm_ops);
CREATE INDEX IF NOT EXISTS variant_ean_trgm ON product_variant USING gin (ean gin_trgm_ops);
CREATE INDEX IF NOT EXISTS variant_upc_trgm ON product_variant USING gin (upc gin_trgm_ops);
ANALYZE product; ANALYZE product_variant;
