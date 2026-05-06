## 0.27.3 (2026-05-06)

### Fix

- **rcm**: PUES-125 check lap for "NaN"s

## 0.27.2 (2026-04-23)

### Fix

- **gui**: single h/v scrollbar for log element

## 0.27.1 (2026-04-23)

### Refactor

- **schedule**: incorrect logging location of years list

## 0.27.0 (2026-04-22)

### Feat

- **docker**: PUES-123 migrate from kong to envoy

## 0.26.5 (2026-04-09)

### Fix

- add missing constructors

## 0.26.4 (2026-04-05)

### Refactor

- pretty printing of seconds to dhms

## 0.26.3 (2026-03-31)

### Fix

- **race-control-messages**: add missing `lap` field
- PUES-119 enforce LF for kong entrypoint script

### Refactor

- split fia-docs helpers from utils for maintainability
- split ingest helpers for maintainability

## 0.26.2 (2026-03-15)

### Fix

- **standings**: PUES-158 naming difference between fastf1 and jolpica

## 0.26.1 (2026-03-06)

### Refactor

- **fia-docs**: PUES-126 minor updates

## 0.26.0 (2026-03-03)

### Feat

- PUES-151 support 2026 for ingestion and fia docs

## 0.25.6 (2026-02-19)

### Perf

- **telemetry**: chunked deletes and commits

## 0.25.5 (2026-02-19)

### Fix

- **jolpica**: PUES-124 guard against missing cache before ingestion
- PUES-154 use correct circuit names

## 0.25.4 (2026-02-17)

### Fix

- **logging**: thread blocking issues with GUI

## 0.25.3 (2026-02-16)

### Fix

- remove better stack logging due to UI hangs

## 0.25.2 (2026-02-16)

### Fix

- **logging**: unblock main thread

## 0.25.1 (2026-02-12)

### Fix

- **telemetry**: incorrect fk names

## 0.25.0 (2026-02-11)

### Feat

- **jolpica-cache**: PUES-125 use jolpica cached lap times

## 0.24.0 (2026-02-09)

### Feat

- **jolpica-cache**: PUES-125 cache lap times

## 0.23.6 (2026-02-06)

### Refactor

- **jolpica-cache**: rename current cache to standings

## 0.23.5 (2026-02-06)

### Refactor

- **jolpica-cache**: rename current cache to standings

## 0.23.4 (2026-02-03)

### Perf

- **telemetry**: PUES-150 offload UUID generation to db

## 0.23.3 (2026-02-03)

### Fix

- link laps to telemetry

## 0.23.2 (2026-02-03)

### Fix

- **telemetry**: proper conversion of fields of type pd.timedelta

### Refactor

- **utils**: PUES-64 handle raised errors from supabase

## 0.23.1 (2026-01-08)

### Fix

- **cache**: add missing lat/long for Madring 2026

## 0.23.0 (2026-01-07)

### Feat

- **telemetry**: PUES-134 delete telemetry for a given year

## 0.22.10 (2026-01-03)

### Fix

- **gui**: handle client connects/disconnects for log element

## 0.22.9 (2026-01-02)

### Fix

- **docker**: fix permissions issue for fastf1-cache

## 0.22.8 (2025-12-31)

### Fix

- PUES-136 guard event schedule ingestion against cache_only flag

## 0.22.7 (2025-12-18)

### Refactor

- **docker**: directory clean up

### Perf

- **docker**: multi stage build for ingestion gui

## 0.22.6 (2025-12-18)

### Fix

- **sessions**: PUES-145 use local/track datetime

## 0.22.5 (2025-12-18)

### Fix

- **circuits**: PUES-131 track map from other sessions

## 0.22.4 (2025-12-14)

### Refactor

- PUES-136 move event schedule ingestion to main

## 0.22.3 (2025-12-09)

### Fix

- **gui**: await coroutine db_size()

## 0.22.2 (2025-11-24)

### Fix

- **fia-docs**: PUES-140 better strategy for ordering/sorting docs

## 0.22.1 (2025-11-18)

### Fix

- **gui**: PUES-137 prevent freeze when querying db during index creation

## 0.22.0 (2025-11-11)

### Feat

- separate force update for fastf1 cache and database entries

## 0.21.16 (2025-11-09)

### Perf

- **jolpica**: "cooldown" not needed anymore due to cache

## 0.21.15 (2025-11-07)

### Fix

- **circuits**: PUES-131 track map from other sessions

## 0.21.14 (2025-11-04)

### Fix

- **drivers**: PUES-132 filter out incorrectly present drivers

## 0.21.13 (2025-11-04)

### Fix

- **drivers**: PUES-132 filter out incorrectly present drivers

## 0.21.12 (2025-10-30)

### Fix

- **circuits**: PUES-131 track map from other sessions

## 0.21.11 (2025-10-29)

### Fix

- **cache**: add missing 2025 US GP jolpica cache

## 0.21.10 (2025-10-29)

### Refactor

- PUES-128 "backport" missing constructors from race session

## 0.21.9 (2025-10-22)

### Fix

- **fia-docs**: PUES-126 remap deviating event names with fastf1

## 0.21.8 (2025-10-20)

### Fix

- **jolpica**: PUES-124 guard against missing cache before ingestion

## 0.21.7 (2025-10-09)

### Fix

- **docker**: correct pathing for reset.sh

## 0.21.6 (2025-10-08)

### Fix

- **fia-docs**: handle duplicate docs

## 0.21.5 (2025-10-06)

### Fix

- **fia-docs**: add missing dockerignore rules

## 0.21.4 (2025-10-06)

### Refactor

- **logging**: guard against betterstack logging failure

## 0.21.3 (2025-10-05)

### Fix

- **fia-docs**: UI success/failure state for ingestion

## 0.21.2 (2025-10-05)

### Fix

- **fia-docs**: better logging, error handling and a single poll button

## 0.21.1 (2025-10-05)

### Fix

- **fia-docs**: ingest to db via a flag

## 0.21.0 (2025-10-05)

### Feat

- PUES-80 integrate fia docs scrape/poll/download

### Fix

- **gui**: decoupled fia docs button state from ingestion

## 0.20.0 (2025-10-01)

### Feat

- populate and use custom jolpica cache

## 0.19.10 (2025-09-29)

### Fix

- **docker**: mount missing fastf1 cache volume

## 0.19.9 (2025-09-11)

### Refactor

- **gui**: convert countdown to dataclass

## 0.19.8 (2025-09-03)

### Fix

- **docker**: remove unused portainer volume

## 0.19.7 (2025-09-02)

### Fix

- **circuit**: remove forced negative rotation

## 0.19.6 (2025-08-24)

### Fix

- use `lap_time` instead of `session_time` for indexing in laps table

## 0.19.5 (2025-08-24)

### Perf

- PUES-103 add indexes based on query performance analysis

## 0.19.4 (2025-08-24)

### Fix

- add confirmation for all destructive operations

## 0.19.3 (2025-08-22)

### Fix

- **services**: add missing FASTF1_CACHE_DIR volume

## 0.19.2 (2025-08-22)

### Fix

- **revert**: dont read telemetry from cache when skipping it

## 0.19.1 (2025-08-22)

### Fix

- **services**: add missing FASTF1_CACHE_DIR env var

## 0.19.0 (2025-08-22)

### Feat

- **gui**: add basic auth

## 0.18.2 (2025-08-20)

### Fix

- **utils**: better handling of fastf1 cache deletion

## 0.18.1 (2025-08-20)

### Fix

- disable FastF1 caching properly

## 0.18.0 (2025-08-19)

### Feat

- add `no_cache` argument to skip FastF1 cache read+write

### Fix

- dont read telemetry from cache when skipping it

## 0.17.1 (2025-08-14)

### Refactor

- PUES-94 centralize logging

## 0.17.0 (2025-08-13)

### Feat

- PUES-99 insert event schedule while ingesting seasons

## 0.16.1 (2025-07-23)

### Refactor

- move cli.py to app/

## 0.16.0 (2025-07-23)

### Feat

- add db-size command to cli
- log for database size PUES-89

### Fix

- remove db size on error
- remove settings adjustments
- reset countdown regardless of success or fail, added docs

## 0.15.0 (2025-07-16)

### Feat

- add shortform for inputs

## 0.14.3 (2025-07-09)

### Fix

- **laps**: check for "None" in tyre compounds

## 0.14.2 (2025-07-09)

### Fix

- **hasura**: missing fields in gql

## 0.14.1 (2025-07-08)

### Fix

- **gui**: check for truthiness in text inputs

## 0.14.0 (2025-06-30)

### Feat

- PUES-84 add missing teams in sprint shootout and qualifying

## 0.13.3 (2025-06-29)

### Fix

- **circuits**: remove double json encoding

## 0.13.2 (2025-06-29)

### Fix

- **circuits**: ingest circuit details from fastest qualifying lap

## 0.13.1 (2025-06-25)

### Fix

- **gui**: fix layout issues due to long log lines

## 0.13.0 (2025-06-22)

### Feat

- PUES-86 replace reflex with nicegui

## 0.12.2 (2025-06-12)

### Fix

- remove unnecessary scheduled_laps property

## 0.12.1 (2025-06-10)

### Fix

- **circuit**: PUES-85 add missing info

## 0.12.0 (2025-06-01)

### Feat

- **circuits**: PUES-85 add trackmap

## 0.11.20 (2025-05-23)

### Fix

- **drivers**: handle nyck de vries name edge case

### Refactor

- **utils**: PUES-64 handle raised errors from supabase

## 0.11.19 (2025-05-17)

### Fix

- **constructors**: PUES-82 all drivers belong to the same constructor

## 0.11.18 (2025-05-06)

### Fix

- **standings**: PUES-79 constructor standings to reference ergast id
- **standings**: PUES-79 reference driver and constructor table

## 0.11.17 (2025-05-04)

### Fix

- **schedule**: handle NaT and empty str

## 0.11.16 (2025-05-04)

### Refactor

- **drivers**: PUES-65 upsert drivers by year and full name

## 0.11.15 (2025-05-03)

### Refactor

- **sql**: use context manager for cursor handling

## 0.11.14 (2025-04-26)

### Perf

- avoid overwhelming fastf1 API (jolpica)

## 0.11.13 (2025-04-23)

### Fix

- **drivers**: PUES-74 valid numbers 1-99 inclusive

## 0.11.12 (2025-04-19)

### Fix

- **schedule**: exclude testing events

## 0.11.11 (2025-04-15)

### Fix

- results quali time attribute keyword change and validate position val
- practice sessions time value is NaT

## 0.11.10 (2025-04-15)

### Fix

- attribute keywords have changed

## 0.11.9 (2025-04-07)

### Fix

- **reflex**: remove duplicate index route

## 0.11.8 (2025-03-24)

### Fix

- cache only ingestion

## 0.11.7 (2025-03-21)

### Fix

- database connection not needed for fastf1 cache updates

## 0.11.6 (2025-03-13)

### Refactor

- upgrade reflex to 0.7.2

## 0.11.5 (2025-03-11)

### Refactor

- **supabase**: rename utils

## 0.11.4 (2025-03-06)

### Perf

- **telemetry**: use pandas for data manipulation

## 0.11.3 (2025-03-01)

### Fix

- PUES-61 session cancelled/never started

## 0.11.2 (2025-02-28)

### Fix

- PUES-52 handle missing position key

## 0.11.1 (2025-02-26)

### Fix

- missing hasura metadata for schedule

## 0.11.0 (2025-02-26)

### Feat

- PUES-60 add event schedule

## 0.10.2 (2025-02-20)

### Fix

- driver standings not inserted

## 0.10.1 (2025-02-15)

### Fix

- PUES-57 session start time

## 0.10.0 (2025-02-11)

### Feat

- add traefik

## 0.9.5 (2025-02-06)

### Fix

- PUES-52 handle missing position key

## 0.9.4 (2025-02-05)

### Fix

- gunicorn timeouts
- incorrect use of background tasks

## 0.9.3 (2025-01-29)

### Fix

- PUES-51 check for existing standings data

## 0.9.2 (2025-01-29)

### Refactor

- **utils**: use kwargs for supabase filtering

## 0.9.1 (2025-01-22)

### Fix

- **utils**: driver_session_id handled incorrectly

## 0.9.0 (2025-01-21)

### Feat

- PUES-37 migrate from enums to enum tables

### Fix

- guard against session load failure

## 0.8.11 (2024-12-20)

### Fix

- PUES-2 better duplicate finding logic

## 0.8.10 (2024-12-11)

### Fix

- issue persists, need to format date the same as db format

## 0.8.9 (2024-12-11)

### Fix

- handle incorrect/missing stint and compound values

## 0.8.8 (2024-12-11)

### Fix

- use date to identify a unique session instead of name

## 0.8.7 (2024-11-30)

### Fix

- PUES-34 database availability sanity check
- **gui**: incorrect button disable logic

### Refactor

- move logger.py to app dir
- PUES-28 simplify folder structure

## 0.8.6 (2024-11-16)

### Fix

- **docker**: check container status before deleting volume

## 0.8.5 (2024-11-08)

### Fix

- **laps**: incorrect total laps

### Refactor

- **utils**: extract directory deletion logic

## 0.8.4 (2024-11-07)

### Refactor

- add missing types

## 0.8.3 (2024-10-31)

### Fix

- **cli**: PUES-25 duplicate inputs not allowed

## 0.8.2 (2024-10-31)

### Refactor

- declutter app.py

## 0.8.1 (2024-10-30)

### Refactor

- **cli**: optimize imports

## 0.8.0 (2024-10-30)

### Feat

- PUES-11 GUI for the application (#4)

## 0.7.0 (2024-10-30)

### Feat

- **cli**: PUES-14 delete database volume

## 0.6.0 (2024-10-29)

### Feat

- **cli**: add new command

### Refactor

- database connection and telemetry types
- **cli**: extracted constants

## 0.5.4 (2024-10-28)

### Refactor

- avoid unnecessary event creation
- avoid unnecessary object creation

## 0.5.3 (2024-10-26)

### Fix

- **telemetry**: add missing fields

## 0.5.2 (2024-10-25)

### Fix

- **track_status**: session time to bigint

## 0.5.1 (2024-10-25)

### Fix

- **track_status**: session time in ms

## 0.5.0 (2024-10-24)

### Feat

- PUES-12 add new commands to cli

## 0.4.1 (2024-10-24)

### Refactor

- **utils**: move util functions to its own file

## 0.4.0 (2024-10-23)

### Feat

- add apache superset

## 0.3.0 (2024-10-22)

### Feat

- PUES-7 support list of arguments in CLI

## 0.2.1 (2024-10-22)

### Fix

- **fastf1**: deprecation warnings

## 0.2.0 (2024-10-07)

### Feat

- bulk insert to reduce insert times
- supabase and hasura selfhost initial setup

### Fix

- **data**: update relevant ids for populating driver_sessions table
- **telemetry**: PUES-4 efficient bulk insert
- check for invalid round number
- ignore missing telemetery
- add missing enums

### Perf

- PUES-6 leverage multithreading
