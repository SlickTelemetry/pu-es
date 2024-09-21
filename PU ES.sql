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
  'wet'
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
  'other',
  'flag',
  'drs',
  'car_event'
);

CREATE TYPE "race_control_messages_flags" AS ENUM (
  'green',
  'red',
  'yellow',
  'clear',
  'chequered'
);

CREATE TYPE "race_control_messages_scopes" AS ENUM (
  'track',
  'sector',
  'driver'
);

CREATE TYPE "telemetry_sources" AS ENUM (
  'car',
  'pos',
  'interpolated'
);

CREATE TYPE "telemetry_car_status" AS ENUM (
  'on_track',
  'off_track'
);

-- 2. Create Base Tables
CREATE TABLE "events" (
  "id" uuid PRIMARY KEY,
  "round_number" integer,
  "country" text,
  "location" text,
  "official_name" text,
  "name" text,
  "date" timestamp,
  "year" integer,
  "format" event_format_choices,
  "f1_api_support" boolean
);

COMMENT ON COLUMN "events"."round_number" IS 'All test sessions = 0';

CREATE TABLE "circuits" (
  "id" uuid PRIMARY KEY,
  "f1_key" integer,
  "name" text,
  "country" text,
  "location" text
);

CREATE TABLE "drivers" (
  "id" uuid PRIMARY KEY,
  "number" int,
  "broadcast_name" text,
  "full_name" text,
  "abbreviation" text,
  "ergast_id" text,
  "first_name" text,
  "last_name" text,
  "headshot_url" text,
  "country_code" text,
  "date_of_birth" date,
  "nationality" text
);

CREATE TABLE "constructors" (
  "id" uuid PRIMARY KEY,
  "name" text,
  "color" text,
  "ergast_id" text,
  "start_year" int,
  "engine" text,
  "nationality" text
);

-- 3. Create Dependent Tables
CREATE TABLE "sessions" (
  "id" uuid PRIMARY KEY,
  "date" timestamp,
  "name" session_name_choices,
  "scheduled_start_time" timestamp,
  "scheduled_start_time_utc" timestamp,
  "scheduled_laps" integer,
  "start_time" timestamp,
  "total_laps" integer,
  "event_id" uuid,
  "circuit_id" uuid
);

ALTER TABLE "sessions" ADD FOREIGN KEY ("event_id") REFERENCES "events" ("id");
ALTER TABLE "sessions" ADD FOREIGN KEY ("circuit_id") REFERENCES "circuits" ("id");

CREATE TABLE "driver_sessions" (
  "id" uuid PRIMARY KEY,
  "driver_id" uuid,
  "session_id" uuid,
  "constructor_id" uuid
);

ALTER TABLE "driver_sessions" ADD FOREIGN KEY ("driver_id") REFERENCES "drivers" ("id");
ALTER TABLE "driver_sessions" ADD FOREIGN KEY ("session_id") REFERENCES "sessions" ("id");
ALTER TABLE "driver_sessions" ADD FOREIGN KEY ("constructor_id") REFERENCES "constructors" ("id");

CREATE TABLE "results" (
  "id" uuid PRIMARY KEY,
  "finishing_position" integer,
  "classified_position" text,
  "grid_position" integer,
  "q1_time" interval,
  "q2_time" interval,
  "q3_time" interval,
  "total_race_time" interval,
  "status" text,
  "points" numeric(5,2),
  "driver_session_id" uuid
);

COMMENT ON COLUMN "results"."finishing_position" IS 'The drivers finishing position (values only given if session is ‘Race’, ‘Qualifying’, ‘Sprint Shootout’, ‘Sprint’, or ‘Sprint Qualifying’';
COMMENT ON COLUMN "results"."classified_position" IS 'This is either an integer value if the driver is officially classified or one of “R” (retired), “D” (disqualified), “E” (excluded), “W” (withdrawn), “F” (failed to qualify) or “N” (not classified)';

ALTER TABLE "results" ADD FOREIGN KEY ("driver_session_id") REFERENCES "driver_sessions" ("id");

CREATE TABLE "laps" (
  "id" uuid PRIMARY KEY,
  "session_time" timestamp,
  "absolute_time" timestamp,
  "lap_time" interval,
  "lap_number" integer,
  "stint" integer,
  "pitout_time" time,
  "pitin_time" time,
  "sector1" interval,
  "sector2" interval,
  "sector3" interval,
  "sector1_ts" timestamp,
  "sector2_ts" timestamp,
  "sector3_ts" timestamp,
  "speed_trap_sector1" numeric,
  "speed_trap_sector2" numeric,
  "speed_trap_fastest_lap" numeric,
  "speed_trap_straight" numeric,
  "is_personal_best" boolean,
  "compound" tyre_compounds,
  "tyre_life" integer,
  "fresh_tyre" boolean,
  "is_accurate" boolean,
  "driver_session_id" uuid
);

ALTER TABLE "laps" ADD FOREIGN KEY ("driver_session_id") REFERENCES "driver_sessions" ("id");

CREATE TABLE "telemetry" (
  "id" uuid PRIMARY KEY,
  "date" timestamp,
  "session_time" interval,
  "time" interval,
  "source" telemetry_sources,
  "driver_ahead" uuid,
  "distance_to_driver_ahead" float,
  "distance" float,
  "relative_distance" float,
  "x" float,
  "y" float,
  "z" float,
  "status" telemetry_car_status,
  "speed" float,
  "drs" integer,
  "rpm" integer,
  "gear" integer,
  "throttle" float,
  "brake" bool,
  "driver_session_id" uuid
);

ALTER TABLE "telemetry" ADD FOREIGN KEY ("driver_ahead") REFERENCES "drivers" ("id");
ALTER TABLE "telemetry" ADD FOREIGN KEY ("driver_session_id") REFERENCES "driver_sessions" ("id");

CREATE TABLE "track_status" (
  "id" uuid PRIMARY KEY,
  "session_time" time,
  "status" text,
  "message" text,
  "session_id" uuid
);

ALTER TABLE "track_status" ADD FOREIGN KEY ("session_id") REFERENCES "sessions" ("id");

CREATE TABLE "race_control_messages" (
  "id" uuid PRIMARY KEY,
  "time" timestamp,
  "category" race_control_messages_categories,
  "message" text,
  "status" text,
  "flag" race_control_messages_flags,
  "scope" race_control_messages_scopes,
  "sector" integer,
  "racing_number" text,
  "session_id" uuid
);

ALTER TABLE "race_control_messages" ADD FOREIGN KEY ("session_id") REFERENCES "sessions" ("id");

CREATE TABLE "weather_data" (
  "id" uuid PRIMARY KEY,
  "session_time" timestamp,
  "humidity" numeric,
  "track_temperature" numeric,
  "air_temperature" numeric,
  "pressure" numeric,
  "rainfall" boolean,
  "wind_direction" integer,
  "wind_speed" numeric,
  "session_id" uuid
);

ALTER TABLE "weather_data" ADD FOREIGN KEY ("session_id") REFERENCES "sessions" ("id");

CREATE TABLE "driver_standings" (
  "id" uuid PRIMARY KEY,
  "position" integer,
  "position_text" text,
  "points" numeric(5,2),
  "wins" integer,
  "season" integer,
  "driver_id" uuid
);

ALTER TABLE "driver_standings" ADD FOREIGN KEY ("driver_id") REFERENCES "drivers" ("id");

CREATE TABLE "constructor_standings" (
  "id" uuid PRIMARY KEY,
  "position" integer,
  "position_text" text,
  "points" numeric(5,2),
  "wins" integer,
  "season" integer,
  "constructor_id" uuid
);

ALTER TABLE "constructor_standings" ADD FOREIGN KEY ("constructor_id") REFERENCES "constructors" ("id");
