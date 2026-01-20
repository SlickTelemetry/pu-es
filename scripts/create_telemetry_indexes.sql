-- Purpose: This script is used to recreate all indexes on the
-- telemetry, telemetry_sources, and telemetry_car_status tables.

-- Primary key indexes for lookup tables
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

-- Telemetry table indexes for query performance
-- Most important: index on driver_session_id for filtering and joins
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = 'idx_telemetry_driver_session_id') THEN
        CREATE INDEX idx_telemetry_driver_session_id ON public.telemetry USING btree (driver_session_id);
    END IF;
END $$;

-- Composite index for time-ordered queries per driver (most common query pattern)
-- This supports queries like: "get all telemetry for driver X ordered by session_time"
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = 'idx_telemetry_driver_session_time') THEN
        CREATE INDEX idx_telemetry_driver_session_time ON public.telemetry USING btree (driver_session_id, session_time);
    END IF;
END $$;

-- Index on date for date-based filtering (if queries filter by date)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = 'idx_telemetry_date') THEN
        CREATE INDEX idx_telemetry_date ON public.telemetry USING btree (date);
    END IF;
END $$;

-- Index on time for absolute time queries (alternative to session_time)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = 'idx_telemetry_time') THEN
        CREATE INDEX idx_telemetry_time ON public.telemetry USING btree (time);
    END IF;
END $$;

-- Index on source for filtering by telemetry source
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = 'idx_telemetry_source') THEN
        CREATE INDEX idx_telemetry_source ON public.telemetry USING btree (source);
    END IF;
END $$;

-- Index on status for filtering by car status
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = 'idx_telemetry_status') THEN
        CREATE INDEX idx_telemetry_status ON public.telemetry USING btree (status);
    END IF;
END $$;

-- Index on lap_id for joining with laps table
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = 'idx_telemetry_lap_id') THEN
        CREATE INDEX idx_telemetry_lap_id ON public.telemetry USING btree (lap_id);
    END IF;
END $$;

-- Composite index for lap-based queries (telemetry grouped by lap)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = 'idx_telemetry_lap_time') THEN
        CREATE INDEX idx_telemetry_lap_time ON public.telemetry USING btree (lap_id, session_time);
    END IF;
END $$;