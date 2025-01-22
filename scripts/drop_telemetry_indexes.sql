-- Purpose: This script is used to drop all indexes and constraints on the
-- telemetry, telemetry_sources, and telemetry_car_status tables.

BEGIN;
ALTER TABLE telemetry DROP CONSTRAINT IF EXISTS telemetry_source_fkey;
ALTER TABLE telemetry DROP CONSTRAINT IF EXISTS telemetry_car_status_fkey;

ALTER TABLE telemetry_sources DROP CONSTRAINT IF EXISTS telemetry_sources_pkey CASCADE;
ALTER TABLE telemetry DROP CONSTRAINT IF EXISTS telemetry_pkey CASCADE;
ALTER TABLE telemetry_car_status DROP CONSTRAINT IF EXISTS telemetry_car_status_pkey CASCADE;

DROP INDEX IF EXISTS telemetry_sources_pkey;
DROP INDEX IF EXISTS telemetry_pkey;
DROP INDEX IF EXISTS telemetry_car_status_pkey;
COMMIT;