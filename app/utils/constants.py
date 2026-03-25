import os
from typing import List

# Ensures that environment variables are loaded from a .env file if not in a Docker environment
if not os.getenv("DOCKER_ENV"):
    from dotenv import load_dotenv

    load_dotenv()

IS_PRODUCTION = os.getenv("DOCKER_ENV") == "prod"

# Better Stack (Logtail) configuration
LOGTAIL_SOURCE_TOKEN = os.getenv("LOGTAIL_SOURCE_TOKEN")
LOGTAIL_HOST = os.getenv("LOGTAIL_HOST")


# Supabase
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SECRET_KEY")
SUPABASE_CONNECTION_STRING = os.getenv("SUPABASE_CONNECTION_STRING")
HASURA_GRAPHQL_ADMIN_SECRET = os.getenv("HASURA_GRAPHQL_ADMIN_SECRET")

# Other
TELEMETRY_DATA_UPLOAD_BATCH_SIZE = 100_000
MIN_YEAR = 2018
MAX_YEAR = 2026
MIN_GPS = 1
MAX_GPS = 24
MIN_SESSIONS = 1
MAX_SESSIONS = 5
FASTF1_CACHE_DIR = os.getenv("FASTF1_CACHE_DIR") or "fastf1-cache"
CACHE_ONLY_SESSION_LOAD_DELAY = 2  # seconds
DB_SIZE_COUNT_DOWN_SECONDS = 86_400  # 24hrs
JOLPICA_CUSTOM_CACHE_PATH = "app/assets/jolpica/"
JOLPICA_CUSTOM_CACHE_STANDINGS_FILE_PATH = JOLPICA_CUSTOM_CACHE_PATH + "standings/"
JOLPICA_CUSTOM_CACHE_LAPS_FILE_PATH = JOLPICA_CUSTOM_CACHE_PATH + "laps/"

# Logging
DEFAULT_LOG_LEVEL = "INFO"
VALID_LOG_LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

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
FIA_DOCUMENTS_TABLE = "fia_documents"

# FIA Documents
FIA_DOCS_USER_AGENTS: List[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",  # noqa: E501
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",  # noqa: E501
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
]

FIA_DOCS_URLS = [
    {
        "year": 2026,
        "link": "https://www.fia.com/documents/championships/fia-formula-one-world-championship-14/season/season-2026-2072",
    },
    {
        "year": 2025,
        "link": "https://www.fia.com/documents/championships/fia-formula-one-world-championship-14/season/season-2025-2071",
    },
    {
        "year": 2024,
        "link": "https://www.fia.com/documents/championships/fia-formula-one-world-championship-14/season/season-2024-2043",
    },
    {
        "year": 2023,
        "link": "https://www.fia.com/documents/championships/fia-formula-one-world-championship-14/season/season-2023-2042",
    },
    {
        "year": 2022,
        "link": "https://www.fia.com/documents/championships/fia-formula-one-world-championship-14/season/season-2022-2005",
    },
    {
        "year": 2021,
        "link": "https://www.fia.com/documents/championships/fia-formula-one-world-championship-14/season/season-2021-1108",
    },
    {
        "year": 2020,
        "link": "https://www.fia.com/documents/championships/fia-formula-one-world-championship-14/season/season-2020-1059",
    },
    {
        "year": 2019,
        "link": "https://www.fia.com/documents/championships/fia-formula-one-world-championship-14/season/season-2019-971",
    },
]

FIA_DOCS_POLL_INTERVAL = 300  # seconds
FIA_DOCS_JSON_OUTPUT_DIR = "app/assets/fia_docs_json"
FIA_DOCS_OUTPUT_DIR = "fia_docs"

# Apply year-specific FIA document name → fastf1 name renames
# https://slicktelemetry.atlassian.net/browse/PUES-6
YEAR_SPECIFIC_MAPPINGS = {
    2020: {
        "Formula 1 70Th Anniversary Grand Prix": "70th Anniversary Grand Prix",
    },
    2021: {
        "Mexican Grand Prix": "Mexico City Grand Prix",
        "Brazilian Grand Prix": "Sao Paulo Grand Prix",
        "Saudi Arabia Grand Prix": "Saudi Arabian Grand Prix",
    },
    2022: {
        "Mexican Grand Prix": "Mexico City Grand Prix",
    },
}

# https://slicktelemetry.atlassian.net/browse/PUES-33
# Special cases where Practice 1 fastest lap data is unavailable or incorrect for trackmap
EXCLUDED_CASES = {
    (2025, 20),  # Mexico City GP - XY data incorrect
    (2023, 11),  # Hungary GP - XY data incorrect
    (2023, 9),  # Austrian GP - telemetry unavailable
    (2021, 13),  # Dutch GP - XY data incorrect
    (2021, 2),  # Emilia Romagna GP - XY data incorrect
    (2020, 8),  # Italian GP - XY data incorrect
}
