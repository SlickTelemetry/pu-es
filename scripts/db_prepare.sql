-- 1. Create Enum Tables
-- https://hasura.io/docs/2.0/schema/postgres/enums/#enums-in-the-hasura-graphql-engine

CREATE TABLE event_format_choices (
  value TEXT PRIMARY KEY,
  comment TEXT
);
ALTER TABLE event_format_choices ENABLE ROW LEVEL SECURITY;

-- https://docs.fastf1.dev/events.html#event-formats
INSERT INTO event_format_choices (value, comment) VALUES
  ('conventional', 'Practice 1, Practice 2, Practice 3, Qualifying, Race'),
  ('sprint', 'Practice 1, Qualifying, Practice 2, Sprint, Race'),
  ('sprint_shootout', 'Practice 1, Qualifying, Sprint Shootout, Sprint, Race'),
  ('sprint_qualifying', 'Practice 1, Sprint Qualifying, Sprint, Qualifying, Race'),
  ('testing', 'no fixed session order; mostly Practice sessions');

CREATE TABLE tyre_compounds (
  value TEXT PRIMARY KEY,
  comment TEXT
);
ALTER TABLE tyre_compounds ENABLE ROW LEVEL SECURITY;

INSERT INTO tyre_compounds (value, comment) VALUES
  ('HYPERSOFT', 'Hypersoft tyre compound'),
  ('ULTRASOFT', 'Ultrasoft tyre compound'),
  ('SUPERSOFT', 'Supersoft tyre compound'),
  ('SOFT', 'Soft tyre compound'),
  ('MEDIUM', 'Medium tyre compound'),
  ('HARD', 'Hard tyre compound'),
  ('INTERMEDIATE', 'Intermediate tyre compound'),
  ('WET', 'Wet tyre compound'),
  ('TEST_UNKNOWN', 'Unknown test tyre compound'),
  ('TEST', 'Test tyre compound'),
  ('UNKNOWN', 'Unknown tyre compound');

CREATE TABLE session_name_choices (
  value TEXT PRIMARY KEY,
  comment TEXT
);
ALTER TABLE session_name_choices ENABLE ROW LEVEL SECURITY;

INSERT INTO session_name_choices (value, comment) VALUES
  ('Practice_1', 'Practice 1 session'),
  ('Practice_2', 'Practice 2 session'),
  ('Practice_3', 'Practice 3 session'),
  ('Qualifying', 'Qualifying session'),
  ('Sprint_Shootout', 'Sprint Shootout session'),
  ('Sprint_Qualifying', 'Sprint Qualifying session'),
  ('Sprint', 'Sprint session'),
  ('Race', 'Race session'),
  ('Test_Session', 'Test session');

CREATE TABLE race_control_messages_categories (
  value TEXT PRIMARY KEY,
  comment TEXT
);
ALTER TABLE race_control_messages_categories ENABLE ROW LEVEL SECURITY;

INSERT INTO race_control_messages_categories (value, comment) VALUES
  ('Other', 'Other category'),
  ('Flag', 'Flag category'),
  ('Drs', 'DRS category'),
  ('CarEvent', 'Car event category'),
  ('SafetyCar', 'Safety car category');

CREATE TABLE race_control_messages_flags (
  value TEXT PRIMARY KEY,
  comment TEXT
);
ALTER TABLE race_control_messages_flags ENABLE ROW LEVEL SECURITY;

INSERT INTO race_control_messages_flags (value, comment) VALUES
  ('GREEN', 'Green flag'),
  ('RED', 'Red flag'),
  ('YELLOW', 'Yellow flag'),
  ('BLUE', 'Blue flag'),
  ('BLACK_AND_WHITE', 'Black and white flag'),
  ('DOUBLE_YELLOW', 'Double yellow flag'),
  ('BLACK', 'Black flag'),
  ('CLEAR', 'Clear flag'),
  ('CHEQUERED', 'Chequered flag');

CREATE TABLE race_control_messages_scopes (
  value TEXT PRIMARY KEY,
  comment TEXT
);
ALTER TABLE race_control_messages_scopes ENABLE ROW LEVEL SECURITY;

INSERT INTO race_control_messages_scopes (value, comment) VALUES
  ('Track', 'Track scope'),
  ('Sector', 'Sector scope'),
  ('Driver', 'Driver scope');

CREATE TABLE telemetry_sources (
  value TEXT PRIMARY KEY,
  comment TEXT
);
ALTER TABLE telemetry_sources ENABLE ROW LEVEL SECURITY;

INSERT INTO telemetry_sources (value, comment) VALUES
  ('car', 'Car telemetry source'),
  ('pos', 'Position telemetry source'),
  ('interpolation', 'Interpolation telemetry source');

CREATE TABLE telemetry_car_status (
  value TEXT PRIMARY KEY,
  comment TEXT
);
ALTER TABLE telemetry_car_status ENABLE ROW LEVEL SECURITY;

INSERT INTO telemetry_car_status (value, comment) VALUES
  ('OnTrack', 'Car is on track'),
  ('OffTrack', 'Car is off track');

-- 2. Create Base Tables
CREATE TABLE "events" (
  "id" TEXT PRIMARY KEY,
  "round_number" INTEGER,
  "country" TEXT,
  "location" TEXT,
  "official_name" TEXT,
  "name" TEXT,
  "date" TEXT,
  "year" INTEGER,
  "format" TEXT,
  "f1_api_support" BOOLEAN
);
ALTER TABLE "events" ENABLE ROW LEVEL SECURITY;
COMMENT ON COLUMN "events"."round_number" IS 'All test sessions = 0';
ALTER TABLE "events" ADD FOREIGN KEY ("format") REFERENCES "event_format_choices" ("value");

CREATE TABLE "circuits" (
  "id" TEXT PRIMARY KEY,
  "f1_key" INTEGER,
  "name" TEXT,
  "country" TEXT,
  "location" TEXT,
  "latitude" NUMERIC,
  "longitude" NUMERIC,
  "year" INTEGER,
  "circuit_details" JSONB
);
ALTER TABLE "circuits" ENABLE ROW LEVEL SECURITY;

CREATE TABLE "drivers" (
  "id" TEXT PRIMARY KEY,
  "number" TEXT,
  "broadcast_name" TEXT,
  "full_name" TEXT,
  "abbreviation" TEXT,
  "ergast_id" TEXT,
  "first_name" TEXT,
  "last_name" TEXT,
  "headshot_url" TEXT,
  "country_code" TEXT,
  "date_of_birth" TEXT,
  "nationality" TEXT,
  "year" INTEGER
);
ALTER TABLE "drivers" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "drivers" ADD CONSTRAINT "drivers_full_name_year_unique" UNIQUE ("full_name", "year");

CREATE TABLE "constructors" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT,
  "color" TEXT,
  "ergast_id" TEXT,
  "start_year" INTEGER,
  "engine" TEXT,
  "nationality" TEXT,
  "year" INTEGER
);
ALTER TABLE "constructors" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "constructors" ADD CONSTRAINT "constructors_ergast_id_year_unique" UNIQUE ("ergast_id", "year");

-- 3. Create Dependent Tables
CREATE TABLE "sessions" (
  "id" TEXT PRIMARY KEY,
  "date" TEXT,
  "name" TEXT,
  "scheduled_start_time" TEXT,
  "scheduled_start_time_utc" TEXT,
  "start_time" NUMERIC,
  "total_laps" INTEGER,
  "event_id" TEXT,
  "circuit_id" TEXT
);
ALTER TABLE "sessions" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "sessions" ADD FOREIGN KEY ("event_id") REFERENCES "events" ("id");
ALTER TABLE "sessions" ADD FOREIGN KEY ("circuit_id") REFERENCES "circuits" ("id");
ALTER TABLE "sessions" ADD FOREIGN KEY ("name") REFERENCES "session_name_choices" ("value");

CREATE TABLE "driver_sessions" (
  "id" TEXT PRIMARY KEY,
  "driver_id" TEXT,
  "session_id" TEXT,
  "constructor_id" TEXT
);
ALTER TABLE "driver_sessions" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "driver_sessions" ADD FOREIGN KEY ("driver_id") REFERENCES "drivers" ("id");
ALTER TABLE "driver_sessions" ADD FOREIGN KEY ("session_id") REFERENCES "sessions" ("id");
ALTER TABLE "driver_sessions" ADD FOREIGN KEY ("constructor_id") REFERENCES "constructors" ("id");

CREATE TABLE "results" (
  "id" TEXT PRIMARY KEY,
  "finishing_position" INTEGER,
  "classified_position" TEXT,
  "grid_position" INTEGER,
  "q1_time" BIGINT,
  "q2_time" BIGINT,
  "q3_time" BIGINT,
  "total_race_time" BIGINT,
  "status" TEXT,
  "points" NUMERIC,
  "laps" NUMERIC,
  "driver_session_id" TEXT
);
ALTER TABLE "results" ENABLE ROW LEVEL SECURITY;
COMMENT ON COLUMN "results"."finishing_position" IS 'The drivers finishing position (values only given if session is ‘Race’, ‘Qualifying’, ‘Sprint Shootout’, ‘Sprint’, or ‘Sprint Qualifying’';
COMMENT ON COLUMN "results"."classified_position" IS 'This is either an INTEGER value if the driver is officially classified or one of “R” (retired), “D” (disqualified), “E” (excluded), “W” (withdrawn), “F” (failed to qualify) or “N” (not classified)';

ALTER TABLE "results" ADD FOREIGN KEY ("driver_session_id") REFERENCES "driver_sessions" ("id");

CREATE TABLE "laps" (
  "id" TEXT PRIMARY KEY,
  "session_time" BIGINT,
  "lap_time" BIGINT,
  "lap_number" INTEGER,
  "stint" INTEGER,
  "pitout_time" BIGINT,
  "pitin_time" BIGINT,
  "sector1" BIGINT,
  "sector2" BIGINT,
  "sector3" BIGINT,
  "sector1_ts" BIGINT,
  "sector2_ts" BIGINT,
  "sector3_ts" BIGINT,
  "speed_trap_sector1" NUMERIC,
  "speed_trap_sector2" NUMERIC,
  "speed_trap_fastest_lap" NUMERIC,
  "speed_trap_straight" NUMERIC,
  "is_personal_best" BOOLEAN,
  "compound" TEXT,
  "tyre_life" INTEGER,
  "fresh_tyre" BOOLEAN,
  "lap_start_time" BIGINT,
  "lap_start_date" TEXT,
  "track_status" TEXT,
  "position" NUMERIC,
  "deleted" BOOLEAN,
  "deleted_reason" TEXT,
  "fastf1_generated" BOOLEAN,
  "is_accurate" BOOLEAN,
  "driver_session_id" TEXT
);
ALTER TABLE "laps" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "laps" ADD FOREIGN KEY ("driver_session_id") REFERENCES "driver_sessions" ("id");
ALTER TABLE "laps" ADD FOREIGN KEY ("compound") REFERENCES "tyre_compounds" ("value");

CREATE TABLE "telemetry" (
  "id" TEXT PRIMARY KEY DEFAULT gen_random_uuid(),
  "date" TEXT,
  "session_time" NUMERIC,
  "time" NUMERIC,
  "source" TEXT,
  "driver_ahead" TEXT,
  "distance_to_driver_ahead" NUMERIC,
  "distance" NUMERIC,
  "relative_distance" NUMERIC,
  "x" NUMERIC,
  "y" NUMERIC,
  "z" NUMERIC,
  "status" TEXT,
  "speed" NUMERIC,
  "drs" INTEGER,
  "rpm" INTEGER,
  "gear" INTEGER,
  "throttle" NUMERIC,
  "brake" BOOLEAN,
  "driver_session_id" TEXT,
  "lap_id" TEXT
);
ALTER TABLE "telemetry" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "telemetry" ADD FOREIGN KEY ("driver_session_id") REFERENCES "driver_sessions" ("id");
ALTER TABLE "telemetry" ADD FOREIGN KEY ("lap_id") REFERENCES "laps" ("id");
ALTER TABLE "telemetry" ADD FOREIGN KEY ("source") REFERENCES "telemetry_sources" ("value");
ALTER TABLE "telemetry" ADD FOREIGN KEY ("status") REFERENCES "telemetry_car_status" ("value");

CREATE TABLE "track_status" (
  "id" TEXT PRIMARY KEY,
  "session_time" BIGINT,
  "status" TEXT,
  "message" TEXT,
  "session_id" TEXT
);
ALTER TABLE "track_status" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "track_status" ADD FOREIGN KEY ("session_id") REFERENCES "sessions" ("id");

CREATE TABLE "race_control_messages" (
  "id" TEXT PRIMARY KEY,
  "time" TEXT,
  "category" TEXT,
  "message" TEXT,
  "status" TEXT,
  "flag" TEXT,
  "scope" TEXT,
  "sector" NUMERIC,
  "racing_number" TEXT,
  "lap" INTEGER,
  "session_id" TEXT
);
ALTER TABLE "race_control_messages" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "race_control_messages" ADD FOREIGN KEY ("session_id") REFERENCES "sessions" ("id");
ALTER TABLE "race_control_messages" ADD FOREIGN KEY ("category") REFERENCES "race_control_messages_categories" ("value");
ALTER TABLE "race_control_messages" ADD FOREIGN KEY ("flag") REFERENCES "race_control_messages_flags" ("value");
ALTER TABLE "race_control_messages" ADD FOREIGN KEY ("scope") REFERENCES "race_control_messages_scopes" ("value");

CREATE TABLE "weather_data" (
  "id" TEXT PRIMARY KEY,
  "session_time" BIGINT,
  "humidity" NUMERIC,
  "track_temperature" NUMERIC,
  "air_temperature" NUMERIC,
  "pressure" NUMERIC,
  "rainfall" BOOLEAN,
  "wind_direction" INTEGER,
  "wind_speed" NUMERIC,
  "session_id" TEXT
);
ALTER TABLE "weather_data" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "weather_data" ADD FOREIGN KEY ("session_id") REFERENCES "sessions" ("id");

CREATE TABLE "driver_standings" (
  "id" TEXT PRIMARY KEY,
  "position" INTEGER,
  "position_text" TEXT,
  "points" NUMERIC,
  "wins" INTEGER,
  "season" INTEGER,
  "round" INTEGER,
  "driver_id" TEXT,
  "driver_full_name" TEXT
);
ALTER TABLE "driver_standings" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "driver_standings"
  ADD CONSTRAINT "driver_standings_full_name_season_fkey"
  FOREIGN KEY ("driver_full_name", "season")
  REFERENCES "drivers" ("full_name", "year");

CREATE TABLE "constructor_standings" (
  "id" TEXT PRIMARY KEY,
  "position" INTEGER,
  "position_text" TEXT,
  "points" NUMERIC,
  "wins" INTEGER,
  "season" INTEGER,
  "round" INTEGER,
  "constructor_id" TEXT
);
ALTER TABLE "constructor_standings" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "constructor_standings"
  ADD CONSTRAINT "constructor_standings_id_season_fkey"
  FOREIGN KEY ("constructor_id", "season")
  REFERENCES "constructors" ("ergast_id", "year");

CREATE TABLE "schedule" (
  "id" TEXT PRIMARY KEY,
  "round_number" INTEGER,
  "year" INTEGER,
  "country" TEXT,
  "location" TEXT,
  "official_event_name" TEXT,
  "event_name" TEXT,
  "event_date" TEXT,
  "event_format" TEXT,
  "session1" TEXT,
  "session1_date" TEXT,
  "session1_date_utc" TEXT,
  "session2" TEXT,
  "session2_date" TEXT,
  "session2_date_utc" TEXT,
  "session3" TEXT,
  "session3_date" TEXT,
  "session3_date_utc" TEXT,
  "session4" TEXT,
  "session4_date" TEXT,
  "session4_date_utc" TEXT,
  "session5" TEXT,
  "session5_date" TEXT,
  "session5_date_utc" TEXT,
  "f1_api_support" BOOLEAN,
  "latitude" NUMERIC,
  "longitude" NUMERIC
);
ALTER TABLE "schedule" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "schedule" ADD FOREIGN KEY ("event_format") REFERENCES "event_format_choices" ("value");
ALTER TABLE "schedule" ADD FOREIGN KEY ("session1") REFERENCES "session_name_choices" ("value");
ALTER TABLE "schedule" ADD FOREIGN KEY ("session2") REFERENCES "session_name_choices" ("value");
ALTER TABLE "schedule" ADD FOREIGN KEY ("session3") REFERENCES "session_name_choices" ("value");
ALTER TABLE "schedule" ADD FOREIGN KEY ("session4") REFERENCES "session_name_choices" ("value");
ALTER TABLE "schedule" ADD FOREIGN KEY ("session5") REFERENCES "session_name_choices" ("value");

-- FIA Documents Table
CREATE TABLE "fia_documents" (
  "id" TEXT PRIMARY KEY,
  "title" TEXT NOT NULL,
  "url" TEXT,
  "publish_time" TIMESTAMP WITH TIME ZONE,
  "event_name" TEXT,
  "year" INTEGER NOT NULL,
  "file_path" TEXT,
  "downloaded" BOOLEAN DEFAULT FALSE,
  "created_at" TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
ALTER TABLE "fia_documents" ENABLE ROW LEVEL SECURITY;

-- Disable the "pg_graphql" extension
DROP extension IF EXISTS pg_graphql;

-- 4. Create Essential Indexes
-- Driver sessions (heavily used in joins)
CREATE INDEX idx_driver_sessions_constructor_id ON driver_sessions (constructor_id);
CREATE INDEX idx_driver_sessions_driver_id ON driver_sessions (driver_id);
CREATE INDEX idx_driver_sessions_session_id ON driver_sessions (session_id);

-- Composite index for main GraphQL pattern
CREATE INDEX idx_driver_sessions_session_driver_constructor ON driver_sessions (session_id, driver_id, constructor_id);

-- Laps (for fastest lap/sector queries)
CREATE INDEX idx_laps_driver_session_id ON laps (driver_session_id);
CREATE INDEX idx_laps_driver_session_lap_time ON laps (driver_session_id, lap_time);
CREATE INDEX idx_laps_driver_session_sector1 ON laps (driver_session_id, sector1);
CREATE INDEX idx_laps_driver_session_sector2 ON laps (driver_session_id, sector2);
CREATE INDEX idx_laps_driver_session_sector3 ON laps (driver_session_id, sector3);
CREATE INDEX idx_laps_driver_session_lap_number ON laps (driver_session_id, lap_number);

-- Add this for overall fastest lap queries
CREATE INDEX idx_laps_lap_time ON laps (lap_time);

-- Results (for race results)
CREATE INDEX idx_results_driver_session_id ON results (driver_session_id);

-- Telemetry (for telemetry queries)
CREATE INDEX idx_telemetry_driver_session_id ON telemetry (driver_session_id);
CREATE INDEX idx_telemetry_driver_session_time ON telemetry (driver_session_id, session_time);
CREATE INDEX idx_telemetry_date ON telemetry (date);
CREATE INDEX idx_telemetry_time ON telemetry (time);
CREATE INDEX idx_telemetry_source ON telemetry (source);
CREATE INDEX idx_telemetry_status ON telemetry (status);

-- Sessions (for event lookups)
CREATE INDEX idx_sessions_event_id ON sessions (event_id);

-- Events (for year/location lookups)
CREATE INDEX idx_events_year_location ON events (year, location);

-- FIA Documents (for document lookups)
CREATE INDEX idx_fia_documents_year ON fia_documents (year);
CREATE INDEX idx_fia_documents_event_name ON fia_documents (event_name);
CREATE INDEX idx_fia_documents_publish_time ON fia_documents (publish_time);
CREATE INDEX idx_fia_documents_year_event ON fia_documents (year, event_name);
