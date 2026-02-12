-- Purpose: This script is used to drop all indexes and constraints on the
-- telemetry, telemetry_sources, and telemetry_car_status tables.

BEGIN;
-- Drop foreign key constraints
ALTER TABLE telemetry DROP CONSTRAINT IF EXISTS telemetry_source_fkey;
ALTER TABLE telemetry DROP CONSTRAINT IF EXISTS telemetry_car_status_fkey;
ALTER TABLE telemetry DROP CONSTRAINT IF EXISTS telemetry_lap_id_fkey;

-- Drop primary key constraints (CASCADE to drop dependent indexes)
ALTER TABLE telemetry_sources DROP CONSTRAINT IF EXISTS telemetry_sources_pkey CASCADE;
ALTER TABLE telemetry DROP CONSTRAINT IF EXISTS telemetry_pkey CASCADE;
ALTER TABLE telemetry_car_status DROP CONSTRAINT IF EXISTS telemetry_car_status_pkey CASCADE;

-- Drop primary key indexes
DROP INDEX IF EXISTS telemetry_sources_pkey;
DROP INDEX IF EXISTS telemetry_pkey;
DROP INDEX IF EXISTS telemetry_car_status_pkey;

-- Drop telemetry table performance indexes
DROP INDEX IF EXISTS idx_telemetry_driver_session_id;
DROP INDEX IF EXISTS idx_telemetry_driver_session_time;
DROP INDEX IF EXISTS idx_telemetry_date;
DROP INDEX IF EXISTS idx_telemetry_time;
DROP INDEX IF EXISTS idx_telemetry_source;
DROP INDEX IF EXISTS idx_telemetry_status;
DROP INDEX IF EXISTS idx_telemetry_lap_id;
DROP INDEX IF EXISTS idx_telemetry_lap_time;
COMMIT;