-- 1. Create Enum Types
CREATE TYPE "event_format_choices" AS ENUM (
  'conventional',
  'sprint_shootout',
  'sprint_qualifying',
  'testing'
);

CREATE TYPE "tyre_compounds" AS ENUM (
  'hypersoft',
  'ultrasoft',
  'supersoft',
  'soft',
  'medium',
  'hard',
  'intermediate',
  'wet',
  'unknown'
);

CREATE TYPE "session_name_choices" AS ENUM (
  'Practice 1',
  'Practice 2',
  'Practice 3',
  'Qualifying',
  'Sprint Shootout',
  'Sprint Qualifying',
  'Sprint',
  'Race',
  'Test Session'
);

CREATE TYPE "data_source_types" AS ENUM (
  'car'
);

CREATE TYPE "race_control_messages_categories" AS ENUM (
  'Other',
  'Flag',
  'Drs',
  'CarEvent',
  'SafetyCar'
);

CREATE TYPE "race_control_messages_flags" AS ENUM (
  'GREEN',
  'RED',
  'YELLOW',
  'BLUE',
  'BLACK AND WHITE',
  'DOUBLE YELLOW',
  'CLEAR',
  'CHEQUERED'
);

CREATE TYPE "race_control_messages_scopes" AS ENUM (
  'Track',
  'Sector',
  'Driver'
);

CREATE TYPE "telemetry_sources" AS ENUM (
  'car',
  'pos',
  'interpolation'
);

CREATE TYPE "telemetry_car_status" AS ENUM (
  'OnTrack',
  'OffTrack'
);

-- 2. Create Base Tables
CREATE TABLE "events" (
  "id" text PRIMARY KEY,
  "round_number" integer,
  "country" text,
  "location" text,
  "official_name" text,
  "name" text,
  "date" text,
  "year" integer,
  "format" event_format_choices,
  "f1_api_support" boolean
);

COMMENT ON COLUMN "events"."round_number" IS 'All test sessions = 0';

CREATE TABLE "circuits" (
  "id" text PRIMARY KEY,
  "f1_key" integer,
  "name" text,
  "country" text,
  "location" text
);

CREATE TABLE "drivers" (
  "id" text PRIMARY KEY,
  "number" text,
  "broadcast_name" text,
  "full_name" text,
  "abbreviation" text,
  "ergast_id" text,
  "first_name" text,
  "last_name" text,
  "headshot_url" text,
  "country_code" text,
  "date_of_birth" text,
  "nationality" text
);

CREATE TABLE "constructors" (
  "id" text PRIMARY KEY,
  "name" text,
  "color" text,
  "ergast_id" text,
  "start_year" int,
  "engine" text,
  "nationality" text
);

-- 3. Create Dependent Tables
CREATE TABLE "sessions" (
  "id" text PRIMARY KEY,
  "date" text,
  "name" session_name_choices,
  "scheduled_start_time" text,
  "scheduled_start_time_utc" text,
  "scheduled_laps" integer,
  "start_time" text,
  "total_laps" integer,
  "event_id" text,
  "circuit_id" text
);

ALTER TABLE "sessions" ADD FOREIGN KEY ("event_id") REFERENCES "events" ("id");
ALTER TABLE "sessions" ADD FOREIGN KEY ("circuit_id") REFERENCES "circuits" ("id");

CREATE TABLE "driver_sessions" (
  "id" text PRIMARY KEY,
  "driver_id" text,
  "session_id" text,
  "constructor_id" text
);

ALTER TABLE "driver_sessions" ADD FOREIGN KEY ("driver_id") REFERENCES "drivers" ("id");
ALTER TABLE "driver_sessions" ADD FOREIGN KEY ("session_id") REFERENCES "sessions" ("id");
ALTER TABLE "driver_sessions" ADD FOREIGN KEY ("constructor_id") REFERENCES "constructors" ("id");

CREATE TABLE "results" (
  "id" text PRIMARY KEY,
  "finishing_position" integer,
  "classified_position" text,
  "grid_position" integer,
  "q1_time" bigint,
  "q2_time" bigint,
  "q3_time" bigint,
  "total_race_time" bigint,
  "status" text,
  "points" numeric,
  "driver_session_id" text
);

COMMENT ON COLUMN "results"."finishing_position" IS 'The drivers finishing position (values only given if session is ‘Race’, ‘Qualifying’, ‘Sprint Shootout’, ‘Sprint’, or ‘Sprint Qualifying’';
COMMENT ON COLUMN "results"."classified_position" IS 'This is either an integer value if the driver is officially classified or one of “R” (retired), “D” (disqualified), “E” (excluded), “W” (withdrawn), “F” (failed to qualify) or “N” (not classified)';

ALTER TABLE "results" ADD FOREIGN KEY ("driver_session_id") REFERENCES "driver_sessions" ("id");

CREATE TABLE "laps" (
  "id" text PRIMARY KEY,
  "session_time" bigint,
  "lap_time" bigint,
  "lap_number" integer,
  "stint" integer,
  "pitout_time" bigint,
  "pitin_time" bigint,
  "sector1" bigint,
  "sector2" bigint,
  "sector3" bigint,
  "sector1_ts" bigint,
  "sector2_ts" bigint,
  "sector3_ts" bigint,
  "speed_trap_sector1" numeric,
  "speed_trap_sector2" numeric,
  "speed_trap_fastest_lap" numeric,
  "speed_trap_straight" numeric,
  "is_personal_best" boolean,
  "compound" tyre_compounds,
  "tyre_life" integer,
  "fresh_tyre" boolean,
  "is_accurate" boolean,
  "driver_session_id" text
);

ALTER TABLE "laps" ADD FOREIGN KEY ("driver_session_id") REFERENCES "driver_sessions" ("id");

CREATE TABLE "telemetry" (
  "id" text PRIMARY KEY,
  "date" text,
  "session_time" bigint,
  "time" bigint,
  "source" telemetry_sources,
  "driver_ahead" text,
  "distance_to_driver_ahead" numeric,
  "distance" numeric,
  "relative_distance" numeric,
  "x" numeric,
  "y" numeric,
  "z" numeric,
  "status" telemetry_car_status,
  "speed" numeric,
  "drs" integer,
  "rpm" integer,
  "gear" integer,
  "throttle" numeric,
  "brake" boolean,
  "driver_session_id" text
);

ALTER TABLE "telemetry" ADD FOREIGN KEY ("driver_ahead") REFERENCES "drivers" ("id");
ALTER TABLE "telemetry" ADD FOREIGN KEY ("driver_session_id") REFERENCES "driver_sessions" ("id");

CREATE TABLE "track_status" (
  "id" text PRIMARY KEY,
  "session_time" bigint,
  "status" text,
  "message" text,
  "session_id" text
);

ALTER TABLE "track_status" ADD FOREIGN KEY ("session_id") REFERENCES "sessions" ("id");

CREATE TABLE "race_control_messages" (
  "id" text PRIMARY KEY,
  "time" text,
  "category" race_control_messages_categories,
  "message" text,
  "status" text,
  "flag" race_control_messages_flags,
  "scope" race_control_messages_scopes,
  "sector" numeric,
  "racing_number" text,
  "session_id" text
);

ALTER TABLE "race_control_messages" ADD FOREIGN KEY ("session_id") REFERENCES "sessions" ("id");

CREATE TABLE "weather_data" (
  "id" text PRIMARY KEY,
  "session_time" bigint,
  "humidity" numeric,
  "track_temperature" numeric,
  "air_temperature" numeric,
  "pressure" numeric,
  "rainfall" boolean,
  "wind_direction" integer,
  "wind_speed" numeric,
  "session_id" text
);

ALTER TABLE "weather_data" ADD FOREIGN KEY ("session_id") REFERENCES "sessions" ("id");

CREATE TABLE "driver_standings" (
  "id" text PRIMARY KEY,
  "position" integer,
  "position_text" text,
  "points" numeric,
  "wins" integer,
  "season" integer,
  "driver_id" text
);

ALTER TABLE "driver_standings" ADD FOREIGN KEY ("driver_id") REFERENCES "drivers" ("id");

CREATE TABLE "constructor_standings" (
  "id" text PRIMARY KEY,
  "position" integer,
  "position_text" text,
  "points" numeric,
  "wins" integer,
  "season" integer,
  "constructor_id" text
);

ALTER TABLE "constructor_standings" ADD FOREIGN KEY ("constructor_id") REFERENCES "constructors" ("id");
