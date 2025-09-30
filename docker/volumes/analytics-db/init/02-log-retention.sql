-- Create a table to store retention policies per source
CREATE TABLE IF NOT EXISTS log_retention_policies (
    source_name text PRIMARY KEY,
    retention_days integer NOT NULL DEFAULT 30,
    CONSTRAINT positive_retention CHECK (retention_days > 0)
);

-- Function to delete old logs based on source-specific retention policies
CREATE OR REPLACE FUNCTION clean_old_logs()
RETURNS void AS $$
DECLARE
    source_record RECORD;
BEGIN
    -- Iterate through each source and apply its retention policy
    FOR source_record IN 
        SELECT s.name, s.token, COALESCE(p.retention_days, 30) as retention_days
        FROM sources s
        LEFT JOIN log_retention_policies p ON s.name = p.source_name
    LOOP
        EXECUTE format(
            'DELETE FROM public.log_events_%s WHERE timestamp < NOW() - INTERVAL ''%s days''',
            replace(source_record.token, '-', '_'),
            source_record.retention_days
        );
    END LOOP;
END;
$$ LANGUAGE plpgsql;

-- Insert default retention policies
INSERT INTO log_retention_policies (source_name, retention_days) VALUES
    ('postgres.logs', 90),           -- Keep DB logs longer
    ('gotrue.logs.prod', 30),        -- Auth service logs
    ('realtime.logs.prod', 30),      -- Realtime service logs
    ('pgbouncer.logs.prod', 30),     -- Connection pooler logs
    ('storage.logs.prod.2', 30),     -- Storage service logs
    ('postgREST.logs.prod', 30),     -- REST API logs
    ('cloudflare.logs.prod', 30),    -- Cloudflare logs
    ('deno-relay-logs', 30),         -- Deno relay logs
    ('deno-subhosting-events', 30)   -- Deno subhosting events
ON CONFLICT (source_name) 
DO UPDATE SET retention_days = EXCLUDED.retention_days;

-- Create a cron job to run the cleanup function daily
-- Install the pg_cron extension if not already installed
CREATE EXTENSION IF NOT EXISTS pg_cron;

-- Schedule the cleanup job to run daily at 2 AM
SELECT cron.schedule('0 2 * * *', $$SELECT clean_old_logs()$$);

-- Grant necessary permissions
GRANT EXECUTE ON FUNCTION clean_old_logs() TO logflare_admin;
GRANT SELECT, INSERT, UPDATE ON log_retention_policies TO logflare_admin;