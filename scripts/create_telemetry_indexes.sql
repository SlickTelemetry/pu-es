-- Purpose: This script is used to recreate all indexes on the
-- telemetry, telemetry_sources, and telemetry_car_status tables.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = 'telemetry_sources_pkey') THEN
        CREATE UNIQUE INDEX telemetry_sources_pkey ON public.telemetry_sources USING btree (value);
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = 'telemetry_pkey') THEN
        CREATE UNIQUE INDEX telemetry_pkey ON public.telemetry USING btree (id);
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = 'telemetry_car_status_pkey') THEN
        CREATE UNIQUE INDEX telemetry_car_status_pkey ON public.telemetry_car_status USING btree (value);
    END IF;
END $$;