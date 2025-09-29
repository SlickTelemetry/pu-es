import os
from datetime import datetime

# Ensures that environment variables are loaded from a .env file if not in a Docker environment
if not os.getenv("DOCKER_ENV"):
    from dotenv import load_dotenv

    load_dotenv()


# Supabase
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SERVICE_ROLE_KEY")
SUPABASE_CONNECTION_STRING = os.getenv("SUPABASE_CONNECTION_STRING")
HASURA_GRAPHQL_ADMIN_SECRET = os.getenv("HASURA_GRAPHQL_ADMIN_SECRET")

# Other
TELEMETRY_DATA_UPLOAD_BATCH_SIZE = 100_000
MIN_YEAR = 2018
MAX_YEAR = datetime.now().year
MIN_GPS = 1
MAX_GPS = 24
MIN_SESSIONS = 1
MAX_SESSIONS = 5
FASTF1_CACHE_DIR = os.getenv("FASTF1_CACHE_DIR") or "fastf1-cache"
CACHE_ONLY_SESSION_LOAD_DELAY = 2  # seconds
DB_SIZE_COUNT_DOWN_SECONDS = 86_400  # 24hrs
JOLPICA_CUSTOM_CACHE_PATH = "app/assets/jolpica/"

# Logging
DEFAULT_LOG_LEVEL = "INFO"
VALID_LOG_LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
BETTERSTACK_SOURCE_TOKEN = os.getenv("BETTERSTACK_SOURCE_TOKEN")
BETTERSTACK_INGEST_HOST = os.getenv("BETTERSTACK_INGEST_HOST")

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
SCHEDULE_TABLE = "schedule"
