-- Purpose: This script is used to clean the public schema of all user generated tables and enums.

DO $$ DECLARE
    r RECORD;
BEGIN
    FOR r IN (SELECT tablename FROM pg_tables WHERE schemaname = 'public') LOOP
        EXECUTE 'drop table if exists ' || quote_ident(r.tablename) || ' cascade';
    END LOOP;
END $$;
