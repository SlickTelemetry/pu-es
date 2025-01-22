# Supabase
SUPABASE_URL = "http://localhost:8000"
SUPABASE_KEY = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyAgCiAgICAicm9sZSI6ICJhbm9uIiwKICAgICJpc3MiOiAic3VwYWJhc2UtZGVtbyIsCiAgICAiaWF0IjogMTY0MTc2OTIwMCwK"
    "ICAgICJleHAiOiAxNzk5NTM1NjAwCn0.dc_X5iR_VP_qT0zsiyj_I_OZ2T9FtRU2BBNWN8Bu4GE"
)
SUPABASE_CONNECTION_STRING = (
    "postgresql://postgres.your-tenant-id:your-super-secret-and-long-postgres-password@localhost:5432/postgres"
)

# Other
TELEMETRY_DATA_UPLOAD_BATCH_SIZE = 100_000
MIN_YEAR = 2018
MAX_YEAR = 2024
MIN_GPS = 1
MAX_GPS = 24
MIN_SESSIONS = 1
MAX_SESSIONS = 5
FASTF1_CACHE_DIR = "fastf1-cache"

# Tables
EVENTS_TABLE = "events"
CIRCUITS_TABLE = "circuits"
SESSIONS_TABLE = "sessions"
DRIVERS_TABLE = "drivers"
DRIVER_SESSIONS_TABLE = "driver_sessions"
CONSTRUCTORS_TABLE = "constructors"
RESULTS_TABLE = "results"
LAPS_TABLE = "laps"
WEATHER_TABLE = "weather_data"
TELEMETRY_TABLE = "telemetry"
TRACK_STATUS_TABLE = "track_status"
DRIVER_STANDINGS_TABLE = "driver_standings"
CONSTRUCTOR_STANDINGS_TABLE = "constructor_standings"
