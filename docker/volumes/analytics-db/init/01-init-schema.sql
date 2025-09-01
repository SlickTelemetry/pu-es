-- Create the analytics schema for Logflare
CREATE SCHEMA IF NOT EXISTS _analytics;
ALTER SCHEMA _analytics OWNER TO logflare_admin;

-- Create the public schema if it doesn't exist (should be default)
CREATE SCHEMA IF NOT EXISTS public;
ALTER SCHEMA public OWNER TO logflare_admin;