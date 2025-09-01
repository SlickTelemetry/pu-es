-- Grant necessary permissions for Logflare
GRANT ALL PRIVILEGES ON SCHEMA _analytics TO logflare_admin;
GRANT ALL PRIVILEGES ON SCHEMA public TO logflare_admin;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA _analytics TO logflare_admin;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO logflare_admin;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA _analytics TO logflare_admin;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO logflare_admin;

-- Set default privileges for future objects
ALTER DEFAULT PRIVILEGES IN SCHEMA _analytics GRANT ALL ON TABLES TO logflare_admin;
ALTER DEFAULT PRIVILEGES IN SCHEMA _analytics GRANT ALL ON SEQUENCES TO logflare_admin;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO logflare_admin;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO logflare_admin;