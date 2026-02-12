-- Purpose: This script is used to recreate all constraints on the
-- telemetry, telemetry_sources, and telemetry_car_status tables.

BEGIN;
ALTER TABLE telemetry_sources ADD CONSTRAINT telemetry_sources_pkey PRIMARY KEY (value);
ALTER TABLE telemetry ADD CONSTRAINT telemetry_pkey PRIMARY KEY (id);
ALTER TABLE telemetry_car_status ADD CONSTRAINT telemetry_car_status_pkey PRIMARY KEY (value);

ALTER TABLE telemetry ADD CONSTRAINT telemetry_source_fkey FOREIGN KEY (source) REFERENCES telemetry_sources (value);
ALTER TABLE telemetry ADD CONSTRAINT telemetry_car_status_fkey FOREIGN KEY (status) REFERENCES telemetry_car_status (value);
ALTER TABLE telemetry ADD CONSTRAINT telemetry_lap_id_fkey FOREIGN KEY (lap_id) REFERENCES laps (id);
COMMIT;