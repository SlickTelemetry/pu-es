import json
import time
import uuid
from typing import Iterable

import fastf1
import fastf1.core
import pandas as pd
from loguru import logger

from app.utils.constants import (
    CIRCUITS_TABLE,
    CONSTRUCTOR_STANDINGS_TABLE,
    CONSTRUCTORS_TABLE,
    DRIVER_SESSIONS_TABLE,
    DRIVER_STANDINGS_TABLE,
    DRIVERS_TABLE,
    EVENTS_TABLE,
    LAPS_TABLE,
    MAX_YEAR,
    MIN_YEAR,
    RESULTS_TABLE,
    SCHEDULE_TABLE,
    SESSIONS_TABLE,
    TELEMETRY_DATA_UPLOAD_BATCH_SIZE,
    TELEMETRY_TABLE,
    TRACK_STATUS_TABLE,
    WEATHER_TABLE,
)
from app.utils.db_clients import DatabaseConnection, SupabaseClient

from ..models import (
    Circuit,
    Constructor,
    ConstructorStanding,
    Driver,
    DriverSession,
    DriverStanding,
    Event,
    Lap,
    RaceControlMessage,
    Result,
    Schedule,
    Session,
    TrackStatus,
    Weather,
)
from .utils import (
    bulk_insert_telemetry_data,
    check_round_exists,
    convert_to_milliseconds,
    find_in_table,
    get_jolpica_circuit_data,
    get_jolpica_constructor_standings,
    get_jolpica_driver_standings,
    insert_into_table,
    read_jolpica_cache_laps,
    remove_accents,
    sanitize_date,
    sanitize_session_name,
    update_table,
    upsert_driver,
    upsert_into_table,
    validate_float,
)

_constructor_overrides = None


def _load_constructor_overrides() -> dict:
    """
    Load constructor overrides from a JSON file.
    """

    global _constructor_overrides
    path = "app/assets/missing_constructors.json"
    try:
        with open(path, "r", encoding="utf-8") as f:
            _constructor_overrides = json.load(f)
    except Exception:
        _constructor_overrides = {}
    return _constructor_overrides


def _get_override_ergast_id(session: fastf1.core.Session, drv: str, driver_info: dict) -> str | None:
    """
    Get the overridden constructor ergast ID for a driver in a session.
    Args:
    - session: The session object.
    - drv: The driver number.
    - driver_info: The driver information dictionary.

    Returns:
    - The overridden constructor ergast ID if found, else None.
    """

    overrides = _load_constructor_overrides()
    year = str(session.event.EventDate.year)
    round_num = str(session.event.RoundNumber)
    session_name = str(session.name)
    # prefer driver number, then full name
    candidates = []
    if drv is not None:
        candidates.append(str(drv))
    full_name = remove_accents(str(driver_info.get("FullName", "") or ""))
    if full_name:
        if full_name.lower() == "nyck de vries":
            full_name = "Nyck de Vries"
        candidates.append(full_name)
    try:
        session_overrides = overrides.get(year, {}).get(round_num, {}).get(session_name, [])
        for entry in session_overrides:
            if ("driver_number" in entry and str(entry["driver_number"]) in candidates) or (
                "driver_full_name" in entry and remove_accents(str(entry["driver_full_name"])) in candidates
            ):
                return str(entry.get("constructor_ergast_id")) or None
    except Exception:
        return None
    return None


def load_session_data(year: int, grand_prix: int, session_number: int):
    """
    Load session data for a given year, grand prix, and session number.

    Args:
    - year: The year of the session.
    - grand_prix: The name of the grand prix.
    - session_number: The number of the session.

    Returns:
    - session: The loaded session data.
    """

    try:
        if check_round_exists(year, grand_prix):
            session = fastf1.get_session(year, grand_prix, session_number)
            session.load()

            if session.session_start_time is None:
                logger.warning(
                    f"No session start time available for {session.name}. The session most likely never started."
                )
                return None

            return session
        else:
            logger.warning(f"No data available for round {grand_prix} in the year {year}.")
            return None
    except Exception as e:
        logger.warning(f"Failed to load session data. Error: {e}")
        return None


def insert_event_data(session: fastf1.core.Session):
    """
    Insert event data into the events table.

    Args:
    - session: The session object containing event data.

    Returns:
    - event_id: The generated event ID.
    """

    event_id = str(uuid.uuid4())
    event_date = session.event["EventDate"]
    date = sanitize_date(event_date)
    year = int(event_date.year)

    try:
        # Check for existing event
        existing_event = find_in_table(EVENTS_TABLE, date=date)
    except Exception as e:
        logger.error(f"Error finding event in table. Error: {e}")
        existing_event = []

    if existing_event and len(existing_event) > 0:
        logger.debug(
            f"Event data for {remove_accents(str(session.event['OfficialEventName']))} already exists. Skipping ingestion."  # noqa: E501
        )

        return str(existing_event[0]["id"])
    else:
        logger.info(f"Inserting event data for {remove_accents(str(session.event['OfficialEventName']))} ...")
        event_data = Event(
            id=event_id,
            round_number=int(session.event["RoundNumber"]),
            country=remove_accents(str(session.event["Country"])),
            location=remove_accents(str(session.event["Location"])),
            official_name=remove_accents(str(session.event["OfficialEventName"])),
            name=remove_accents(str(session.event["EventName"])),
            date=date,
            year=year,
            format=session.event["EventFormat"],
            f1_api_support=session.event["F1ApiSupport"],
        )
        try:
            insert_into_table(EVENTS_TABLE, event_data.model_dump())
        except Exception as e:
            logger.error(f"Error inserting event data. Error: {e}")
            return None
        logger.info(f"Event data insert successful for {remove_accents(str(session.event['OfficialEventName']))}.")

        return event_id


def insert_circuit_data(session: fastf1.core.Session, year: int, grand_prix: int):
    """
    Inserts circuit data into the database.

    Args:
    - session: The session object containing the circuit information.
    - year: The year of the event.
    - grand_prix: The grand prix number of the event.

    Returns:
    - circuit_id: The ID of the inserted circuit.
    """

    circuit_id = str(uuid.uuid4())
    circuit_key = session.session_info["Meeting"]["Circuit"]["Key"]
    circuit_location = remove_accents(str(session.event["Location"]))

    # Check if circuit already exists
    try:
        existing_circuit = find_in_table(CIRCUITS_TABLE, year=year, f1_key=circuit_key)
    except Exception as e:
        logger.error(f"Error finding circuit in table. Error: {e}")
        existing_circuit = []

    if existing_circuit and len(existing_circuit) > 0:
        logger.debug(f"Circuit with F1 key {circuit_key} already exists. Skipping ingestion.")
        existing_circuit_id = existing_circuit[0]["id"]

        # Insert circuit details if they are not already set
        # https://slicktelemetry.youtrack.cloud/issue/PUES-131
        try:
            existing_details = existing_circuit[0].get("circuit_details")
        except Exception:
            existing_details = None

        # Only attempt an insert if details are missing
        if not existing_details:
            circuit_details = None
            try:
                # Try to build circuit details from sessions 2 through 5 if telemetry is available
                for session_number in range(2, 6):
                    if circuit_details:
                        break
                    try:
                        temp_session = load_session_data(year, grand_prix, session_number)
                        if temp_session is None:
                            continue
                        telemetry_data = temp_session.laps.pick_fastest().telemetry
                        if telemetry_data is None or telemetry_data.empty:
                            continue
                        xy_values = telemetry_data[["X", "Y"]]
                        circuit_info = temp_session.get_circuit_info()
                        circuit_details = {
                            "corners": circuit_info.corners.to_dict(orient="records"),
                            "marshal_lights": circuit_info.marshal_lights.to_dict(orient="records"),
                            "marshal_sectors": circuit_info.marshal_sectors.to_dict(orient="records"),
                            "rotation": -circuit_info.rotation,
                            "xy_values": xy_values.to_dict(orient="records"),
                        }
                    except Exception as inner_e:
                        logger.debug(f"Circuit details not available from session {session_number}. Error: {inner_e}")
            except Exception as e:
                logger.debug(f"Circuit details loop failed. Error: {e}")

            if circuit_details:
                try:
                    update_table(
                        CIRCUITS_TABLE,
                        {"circuit_details": circuit_details},
                        id=existing_circuit_id,
                    )
                    logger.warning(f"Updated circuit details for existing circuit id {existing_circuit_id}.")
                except Exception as e:
                    logger.error(f"Failed to update circuit details for circuit id {existing_circuit_id}. Error: {e}")

        return str(existing_circuit_id)
    else:
        logger.info(f"Inserting circuit data for {circuit_location} ...")

        latitude = None
        longitude = None

        circuit_name = circuit_location
        try:
            # Get circuit data from Jolpica standings cache (year + event/gp)
            jolpica_circuit_data = get_jolpica_circuit_data(year, grand_prix)
            if jolpica_circuit_data:
                if "circuitName" in jolpica_circuit_data and jolpica_circuit_data["circuitName"]:
                    circuit_name = str(jolpica_circuit_data["circuitName"]).strip()
                if "location" in jolpica_circuit_data:
                    latitude = jolpica_circuit_data["location"].get("lat")
                    longitude = jolpica_circuit_data["location"].get("long")
        except Exception as e:
            logger.error(f"Failed to fetch circuit data from Jolpica standings cache: {e}")

        circuit_details = None

        # https://slicktelemetry.youtrack.cloud/issue/PUES-131
        # Special cases where Practice 1 fastest lap data is unavailable or incorrect for trackmap
        excluded_cases = {
            (2025, 20),  # Mexico City GP - XY data incorrect
            (2023, 11),  # Hungary GP - XY data incorrect
            (2023, 9),  # Austrian GP - telemetry unavailable
            (2021, 13),  # Dutch GP - XY data incorrect
            (2021, 2),  # Emilia Romagna GP - XY data incorrect
            (2020, 8),  # Italian GP - XY data incorrect
        }

        # Get track map data from Practice 1 if not a special case
        if (year, grand_prix) not in excluded_cases:
            try:
                telemetry_data = session.laps.pick_fastest().telemetry
                xy_values = telemetry_data[["X", "Y"]]

                # Get circuit info and combine with XY values
                circuit_info = session.get_circuit_info()
                circuit_details = {
                    "corners": circuit_info.corners.to_dict(orient="records"),
                    "marshal_lights": circuit_info.marshal_lights.to_dict(orient="records"),
                    "marshal_sectors": circuit_info.marshal_sectors.to_dict(orient="records"),
                    "rotation": -circuit_info.rotation,
                    "xy_values": xy_values.to_dict(orient="records"),
                }
            except Exception as e:
                logger.warning(f"Error fetching circuit details for Practice 1: {e}")
                circuit_details = None

        circuit_data = Circuit(
            id=circuit_id,
            f1_key=circuit_key,
            name=circuit_name,
            country=remove_accents(str(session.event["Country"])),
            location=circuit_location,
            latitude=latitude,
            longitude=longitude,
            year=year,
            circuit_details=json.dumps(circuit_details) if circuit_details else None,
        )
        try:
            insert_into_table(CIRCUITS_TABLE, circuit_data.model_dump())
        except Exception as e:
            logger.error(f"Error inserting circuit data. Error: {e}")
            return None
        logger.info(f"Circuit data insert successful for {circuit_name}.")

        return circuit_id


def insert_session_data(session: fastf1.core.Session, event_id: str, circuit_id: str, session_number: int):
    """
    Insert session data into the database.

    Args:
    - session: The session object containing the session data.
    - event_id: The ID of the event associated with the session.
    - circuit_id: The ID of the circuit associated with the session.
    - session_number: The number of the session.

    Returns:
    - session_id: The ID of the inserted session.
    """

    logger.info(f"Inserting session data for {session.name} ...")

    session_id = str(uuid.uuid4())
    name = str(session.name).strip().replace(" ", "_")
    scheduled_start_time = session.event[f"Session{session_number}Date"]
    scheduled_start_time_utc = session.event[f"Session{session_number}DateUtc"]

    session_data = Session(
        id=session_id,
        date=sanitize_date(session.date),
        name=name,
        scheduled_start_time=sanitize_date(scheduled_start_time),
        scheduled_start_time_utc=sanitize_date(scheduled_start_time_utc),
        start_time=session.session_start_time.total_seconds(),
        total_laps=session.total_laps,
        event_id=event_id,
        circuit_id=circuit_id,
    )
    try:
        insert_into_table(SESSIONS_TABLE, session_data.model_dump())
    except Exception as e:
        logger.error(f"Error inserting session data. Error: {e}")
        return None
    logger.info(f"Session data insert successful for {session.name}.")

    return session_id


def insert_drivers_and_sessions(session: fastf1.core.Session, session_id: str):
    """
    Inserts drivers and driver sessions into the database.

    Args:
    - session: The session object.
    - session_id: The ID of the session.

    Returns:
    - (driver_map, driver_session_map): A tuple containing two dictionaries.
        - The first dictionary maps driver numbers to driver IDs.
        - The second dictionary maps driver numbers to driver session IDs.
    """

    filtered_results = _filter_session_results(session, session.results)

    drivers = filtered_results["DriverNumber"].tolist()
    driver_map = {}  # Map driver number to driver ID
    driver_session_map = {}  # Map driver number to driver_session ID

    if session.event.EventDate.year < 2026 and len(drivers) != 20:
        logger.warning(
            f"{len(drivers)} drivers found in session results for year {session.event.EventDate.year}. Expected 10."  # noqa: E501
        )
    elif session.event.EventDate.year >= 2026 and len(drivers) != 22:
        logger.warning(
            f"{len(drivers)} drivers found in session results for year {session.event.EventDate.year}. Expected 11."  # noqa: E501
        )

    for drv in drivers:
        # Check if DriverNumber is between 1 and 99
        if not (1 <= int(drv) <= 99):
            logger.warning(f"Driver number {drv} for is not valid. Skipping ingestion.")
            continue

        driver_result = session.get_driver(drv)
        driver_id = str(uuid.uuid4())
        driver_map[drv] = driver_id  # Map for later use

        driver_full_name = remove_accents(str(driver_result["FullName"]))

        # https://slicktelemetry.youtrack.cloud/issue/PUES-81
        # Check if the deaccented name lower case is "nyck de vries" and set the full name accordingly
        if driver_full_name.lower() == "nyck de vries":
            driver_full_name = "Nyck de Vries"

        try:
            # Check if driver already exists
            existing_driver_by_full_name = find_in_table(
                DRIVERS_TABLE,
                year=session.event.EventDate.year,
                full_name=driver_full_name,
            )
        except Exception as e:
            logger.error(f"Error finding driver in table. Error: {e}")
            existing_driver_by_full_name = []

        if existing_driver_by_full_name and len(existing_driver_by_full_name) > 0:
            existing_driver_by_full_name = [Driver(**d) for d in existing_driver_by_full_name]
            driver_id = existing_driver_by_full_name[0].id
            driver_map[drv] = driver_id

        # Insert into 'drivers' table
        logger.debug(f"Inserting driver data for {driver_full_name} ...")

        driver_data = Driver(
            id=driver_id,
            number=driver_result["DriverNumber"],
            broadcast_name=None,
            full_name=driver_full_name,
            abbreviation=None,
            ergast_id=driver_result["DriverId"] if driver_result["DriverId"] != "nan" else None,
            first_name=remove_accents(str(driver_result["FirstName"])),
            last_name=remove_accents(str(driver_result["LastName"])),
            headshot_url=driver_result["HeadshotUrl"]
            if driver_result["HeadshotUrl"] != "nan" and driver_result["HeadshotUrl"] != "None"
            else None,
            country_code=driver_result["CountryCode"] if driver_result["CountryCode"] != "nan" else None,
            date_of_birth=None,  # If available
            nationality=None,  # If available
            year=session.event.EventDate.year,
        )

        # https://slicktelemetry.youtrack.cloud/issue/PUES-76
        # Don't use broadcast name and abbreviation for year 2023 gp 11 session 1
        if not (
            session.event.EventDate.year == 2023 and session.event.RoundNumber == 11 and session.name == "Practice 1"
        ):
            driver_data.broadcast_name = (
                driver_result["BroadcastName"] if driver_result["BroadcastName"] != "nan" else None
            )
            driver_data.abbreviation = driver_result["Abbreviation"]

        upsert_driver(driver_data)
        logger.debug(f"Driver data insert successful for {remove_accents(str(driver_result['FullName']))}")

        # Insert into 'driver_sessions' table
        logger.debug(f"Inserting driver session data for {remove_accents(str(driver_result['FullName']))} ...")
        driver_session_id = str(uuid.uuid4())
        driver_session_data = DriverSession(
            id=driver_session_id,
            driver_id=driver_id,
            session_id=session_id,
            constructor_id=None,  # Will handle constructors next
        )

        try:
            insert_into_table(DRIVER_SESSIONS_TABLE, driver_session_data.model_dump())
        except Exception as e:
            logger.error(f"Error inserting driver session data. Error: {e}")
            continue
        logger.debug(f"Driver session data insert successful for {remove_accents(str(driver_result['FullName']))}.")
        driver_session_map[drv] = driver_session_id

    return driver_map, driver_session_map


def insert_constructors(session: fastf1.core.Session, year: int, grand_prix: int, session_number: int):
    """
    Insert constructors into the 'constructors' table.

    Args:
    - session: The session object containing the results.
    - year: The year of the event.
    - grand_prix: The grand prix number of the event.
    - session_number: The number of the session.

    Returns:
    - constructor_map: A dictionary mapping constructor names to constructor IDs.
    """

    # replace nan with "red_bull" in rows with TeamName = Red Bull Racing in session.results for 2023 round 22 session 1
    # https://slicktelemetry.youtrack.cloud/issue/PUES-147
    if year == 2023 and grand_prix == 22 and session_number == 1:
        session.results.loc[session.results["TeamName"] == "Red Bull Racing", "TeamId"] = session.results.loc[
            session.results["TeamName"] == "Red Bull Racing", "TeamId"
        ].replace("nan", "red_bull")

    # replace nan with "aston_martin" in rows with TeamName = Aston Martin in session.results for 2025 round 24 session 1 # noqa: E501
    # https://slicktelemetry.youtrack.cloud/issue/PUES-147
    if year == 2025 and grand_prix == 24 and session_number == 1:
        session.results.loc[session.results["TeamName"] == "Aston Martin", "TeamId"] = session.results.loc[
            session.results["TeamName"] == "Aston Martin", "TeamId"
        ].replace("nan", "aston_martin")

    # Filter out rows using boolean indexing
    constructor_ids = session.results["TeamId"][
        (session.results["TeamId"] != "nan") & (session.results["TeamId"] != "None") & (session.results["TeamId"] != "")
    ].unique()

    if year < 2026 and len(constructor_ids) != 10:
        logger.warning(
            f"{len(constructor_ids)} constructors found in session results for year {year}. Expected 10."  # noqa: E501
        )
    elif year >= 2026 and len(constructor_ids) != 11:
        logger.warning(
            f"{len(constructor_ids)} constructors found in session results for year {year}. Expected 11."  # noqa: E501
        )

    constructor_map = {}  # Maps constructor name to constructor ID
    constructor_data_list = []

    if len(constructor_ids) > 0:
        for constructor_ergast_id in constructor_ids:
            constructor_id = str(uuid.uuid4())

            constructor_row = session.results[session.results["TeamId"] == constructor_ergast_id].iloc[0]
            constructor_name = constructor_row.get("TeamName", None)
            color = constructor_row.get("TeamColor", None)

            # Check if constructor already exists
            try:
                existing_constructor_by_ergast_id = find_in_table(
                    CONSTRUCTORS_TABLE,
                    year=year,
                    ergast_id=constructor_ergast_id,
                )
            except Exception as e:
                logger.error(f"Error finding constructor in table. Error: {e}")
                existing_constructor_by_ergast_id = []

            if existing_constructor_by_ergast_id and len(existing_constructor_by_ergast_id) > 0:
                constructor_map[constructor_ergast_id] = existing_constructor_by_ergast_id[0]["id"]
                logger.debug(
                    f"Constructor with name {remove_accents(str(constructor_name))} already exists. Skipping ingestion."
                )
            else:
                constructor_map[constructor_ergast_id] = constructor_id
                constructor_data = Constructor(
                    id=constructor_id,
                    name=remove_accents(str(constructor_name)),
                    color=color,
                    ergast_id=constructor_ergast_id,
                    start_year=None,
                    engine=None,
                    nationality=None,
                    year=year,
                )
                constructor_data_list.append(constructor_data.model_dump())

        # bulk insert if there are any new constructors
        if len(constructor_data_list) > 0:
            logger.info("Inserting constructor data ...")
            try:
                insert_into_table(CONSTRUCTORS_TABLE, constructor_data_list)
            except Exception as e:
                logger.error(f"Error inserting constructor data. Error: {e}")
            logger.info("Constructor data insert successful.")
    else:
        logger.warning("No constructor data found.")

    return constructor_map


def update_driver_sessions_with_constructor(
    session: fastf1.core.Session,
    session_id: str,
    driver_map: dict,
    constructor_map: dict,
    event_id: str,
):
    """
    Updates the 'driver_sessions' table with the corresponding constructor_id for each driver in the session.

    Args:
    - session: The session object containing the drivers.
    - session_id: The ID of the session.
    - driver_map: A dictionary mapping driver names to driver IDs.
    - constructor_map: A dictionary mapping constructor names to constructor IDs.
    - event_id: The ID of the event associated with the session.
    """

    if not constructor_map:
        logger.warning("No constructors found.")
        return

    supabase = SupabaseClient.get_client()
    if supabase is None:
        logger.error("Supabase client not found.")
        return

    if session.event.EventDate.year < 2026 and len(session.drivers) != 20:
        logger.warning(
            f"{len(session.drivers)} drivers found in session results for year {session.event.EventDate.year}. Expected 20."  # noqa: E501
        )
    elif session.event.EventDate.year >= 2026 and len(session.drivers) != 22:
        logger.warning(
            f"{len(session.drivers)} drivers found in session results for year {session.event.EventDate.year}. Expected 22."  # noqa: E501
        )

    # Build driver_id -> constructor_id mapping
    driver_constructor_map = {}

    filtered_results = _filter_session_results(session, session.results)

    for drv in filtered_results["DriverNumber"].tolist():
        # Check if DriverNumber is between 1 and 99
        if not (1 <= int(drv) <= 99):
            logger.warning(f"Driver number {drv} is not valid. Skipping ingestion.")
            continue

        driver_info = session.get_driver(drv)
        driver_id = driver_map[drv]
        constructor_ergast_id = driver_info.get("TeamId")
        # treat missing markers as missing
        if constructor_ergast_id in (None, "nan", "None", ""):
            # try JSON overrides
            constructor_ergast_id = _get_override_ergast_id(session, drv, driver_info)
            if not constructor_ergast_id:
                logger.warning(
                    f"No constructor data available for driver {remove_accents(str(driver_info['FullName']))}. Skipping."  # noqa: E501
                )
                continue
        # map ergast id -> internal constructor id
        constructor_id = constructor_map.get(constructor_ergast_id)
        if not constructor_id:
            logger.warning(
                f"Constructor ergast id {constructor_ergast_id} for driver {drv} not found in constructor_map. Skipping."  # noqa: E501
            )
            continue

        # Build mapping for backporting to sprint sessions
        driver_constructor_map[driver_id] = constructor_id

        # Update 'driver_sessions' table
        try:
            logger.debug(f"Updating driver_sessions for driver {driver_id} with constructor {constructor_id}")
            update_table(
                DRIVER_SESSIONS_TABLE,
                {"constructor_id": constructor_id},
                driver_id=driver_id,
                session_id=session_id,
            )
            logger.debug(f"Driver {driver_id} update successful with constructor {constructor_id}.")
        except Exception as e:
            logger.error(f"Exception when updating driver_sessions for driver {driver_id}. Error: {e}")

    # Backport constructors to Sprint Qualifying/Shootout sessions in sprint weekends
    if session.name == "Race" and constructor_map:
        event_format = session.event["EventFormat"]
        if event_format in ["sprint_shootout", "sprint_qualifying"]:
            logger.warning(
                f"Sprint weekend detected (format: {event_format}). "
                f"Backporting constructors to Sprint Qualifying/Shootout sessions."
            )
            _backport_constructors_to_sprint_sessions(event_id, driver_constructor_map)


def _backport_constructors_to_sprint_sessions(
    event_id: str,
    driver_constructor_map: dict,
):
    """
    Backports constructor information from Race session to Sprint Qualifying/Shootout sessions.

    Args:
    - event_id: The ID of the event.
    - driver_constructor_map: A dictionary mapping driver_id to constructor_id from the Race session.
    """

    # Find Sprint Qualifying and Sprint Shootout sessions for this event
    try:
        # Query all sessions for this event and filter by name
        all_sessions = find_in_table(SESSIONS_TABLE, limit=5, event_id=event_id)

        # Filter for Sprint Qualifying or Sprint Shootout sessions
        sprint_sessions = [s for s in all_sessions if s["name"] in ["Sprint_Qualifying", "Sprint_Shootout"]]
    except Exception as e:
        logger.error(f"Error finding sprint sessions for event {event_id}. Error: {e}")
        return

    if not sprint_sessions:
        logger.debug("No Sprint Qualifying or Sprint Shootout sessions found for this event.")
        return

    logger.warning(f"Found {len(sprint_sessions)} sprint session(s) to backport constructors to.")

    # For each sprint session, update driver_sessions with constructor data
    for sprint_session in sprint_sessions:
        sprint_session_id = sprint_session["id"]

        # Get all driver sessions for this sprint session
        try:
            driver_sessions = find_in_table(
                DRIVER_SESSIONS_TABLE,
                limit=-1,
                session_id=sprint_session_id,
            )
            logger.debug(f"Found {len(driver_sessions)} driver sessions for sprint session {sprint_session_id}.")
        except Exception as e:
            logger.error(f"Error finding driver sessions for sprint session {sprint_session_id}. Error: {e}")
            continue

        if not driver_sessions:
            logger.debug(f"No driver sessions found for sprint session {sprint_session_id}.")
            continue

        # Update each driver session with constructor from Race session
        for driver_session in driver_sessions:
            driver_id = driver_session["driver_id"]

            # Get the constructor ID for this driver from the pre-built mapping
            constructor_id = driver_constructor_map.get(driver_id)

            if not constructor_id:
                logger.debug(f"No constructor found for driver {driver_id} in Race session.")
                continue

            # Update the driver_session with constructor_id
            try:
                update_table(
                    DRIVER_SESSIONS_TABLE,
                    {"constructor_id": constructor_id},
                    id=driver_session["id"],
                )
                logger.debug(f"Backported constructor {constructor_id} to driver session {driver_session['id']}.")
            except Exception as e:
                logger.error(f"Error updating driver session {driver_session['id']} with constructor. Error: {e}")

    logger.info("Successfully backported constructors to Sprint Qualifying/Shootout sessions.")


def insert_results(session: fastf1.core.Session, driver_session_map: dict):
    """
    Inserts the results data into the 'results' table.

    Args:
    - session: The session data.
    - driver_session_map: A dictionary mapping driver numbers to driver session IDs.
    """

    if session.results.empty:
        logger.error("No results data available.")

        return

    if session.event.EventDate.year < 2026 and len(session.results) != 20:
        logger.warning(
            f"{len(session.results)} driver results found in session results for year {session.event.EventDate.year}. Expected 20."  # noqa: E501
        )
    elif session.event.EventDate.year >= 2026 and len(session.results) != 22:
        logger.warning(
            f"{len(session.results)} driver results found in session results for year {session.event.EventDate.year}. Expected 22."  # noqa: E501
        )

    results_list = []

    filtered_results = _filter_session_results(session, session.results)

    for _, result in filtered_results.iterrows():
        # Check if DriverNumber is between 1 and 99
        if not (1 <= int(result["DriverNumber"]) <= 99):
            logger.warning(f"Driver number {result['DriverNumber']} is not valid. Skipping ingestion.")
            continue

        result_id = str(uuid.uuid4())
        driver_session_id = str(driver_session_map.get(result["DriverNumber"]))

        result_data = Result(
            id=result_id,
            finishing_position=validate_float(result, "Position"),
            classified_position=result["ClassifiedPosition"],
            grid_position=validate_float(result, "GridPosition"),
            q1_time=convert_to_milliseconds(result.get("Q1")),
            q2_time=convert_to_milliseconds(result.get("Q2")),
            q3_time=convert_to_milliseconds(result.get("Q3")),
            total_race_time=convert_to_milliseconds(result.get("Time")),
            status=result["Status"],
            points=validate_float(result, "Points"),
            laps=validate_float(result, "Laps"),
            driver_session_id=driver_session_id,
        )
        results_list.append(result_data.model_dump())

    # bulk insert
    logger.info("Inserting results data ...")
    try:
        insert_into_table(RESULTS_TABLE, results_list)
    except Exception as e:
        logger.error(f"Error inserting results data: {e}")
        return
    logger.info("Results data insert successful.")


def insert_standings(year: int, grand_prix: int):
    """
    Inserts the driver and constructors standings data.
    """

    try:
        # Check if driver standings already exist
        existing_driver_standings = find_in_table(DRIVER_STANDINGS_TABLE, season=year, round=grand_prix)
        if existing_driver_standings and len(existing_driver_standings) > 0:
            logger.debug("Driver standings already exist. Skipping ingestion.")
        else:
            logger.info("Inserting driver standings data ...")

            # Get driver standings from Jolpica cache
            driver_standings_data = get_jolpica_driver_standings(year, grand_prix)

            for driver_standing in driver_standings_data:
                driver_id = driver_standing.get("driverId")
                driver_full_name = driver_standing.get("givenName", "") + " " + driver_standing.get("familyName", "")

                # Name mismatch in Jolpica standings and FastF1 for 2026
                # (Andrea Kimi Antonelli vs Kimi Antonelli respectively)
                # https://slicktelemetry.youtrack.cloud/issue/PUES-158
                if year == 2026 and driver_full_name.lower() == "andrea kimi antonelli":
                    driver_full_name = "Kimi Antonelli"

                driver_standing_obj = DriverStanding(
                    id=str(uuid.uuid4()),
                    position=driver_standing.get("position"),
                    position_text=str(driver_standing.get("positionText", "")),
                    points=float(driver_standing.get("points", 0)),
                    wins=int(driver_standing.get("wins", 0)),
                    season=year,
                    round=grand_prix,
                    driver_id=str(driver_id) if driver_id else "",
                    driver_full_name=remove_accents(str(driver_full_name)),
                )

                try:
                    insert_into_table(DRIVER_STANDINGS_TABLE, driver_standing_obj.model_dump())
                except Exception as e:
                    logger.error(f"Error inserting driver standings data for driver {driver_id}. Error: {e}")

            logger.info("Driver standings data insert successful.")
    except Exception as e:
        logger.error(f"Error inserting driver standings data: {e}")

    try:
        # Check if constructor standings already exist
        existing_constructor_standings = find_in_table(CONSTRUCTOR_STANDINGS_TABLE, season=year, round=grand_prix)
        if existing_constructor_standings and len(existing_constructor_standings) > 0:
            logger.debug("Constructor standings already exist. Skipping ingestion.")
        else:
            logger.info("Inserting constructor standings data ...")

            # Get constructor standings from Jolpica cache
            constructor_standings_data = get_jolpica_constructor_standings(year, grand_prix)

            for constructor_standing in constructor_standings_data:
                constructor_id = constructor_standing.get("constructorId")

                constructor_standing_obj = ConstructorStanding(
                    id=str(uuid.uuid4()),
                    position=constructor_standing.get("position"),
                    position_text=str(constructor_standing.get("positionText", "")),
                    points=float(constructor_standing.get("points", 0)),
                    wins=int(constructor_standing.get("wins", 0)),
                    season=year,
                    round=grand_prix,
                    constructor_id=str(constructor_id) if constructor_id else "",
                )

                try:
                    insert_into_table(CONSTRUCTOR_STANDINGS_TABLE, constructor_standing_obj.model_dump())
                except Exception as e:
                    logger.error(
                        f"Error inserting constructor standings data for constructor {constructor_id}. Error: {e}"
                    )

            logger.info("Constructor standings data insert successful.")
    except Exception as e:
        logger.error(f"Error inserting constructor standings data. Error: {e}")


def insert_laps_data(session: fastf1.core.Session, driver_session_map: dict) -> dict:
    """
    Insert laps data into the database.

    Args:
    - session: The session object containing laps data.
    - driver_session_map: A dictionary mapping driver numbers to driver session IDs.
    """

    lap_id_map: dict[tuple[int, int], str] = {}

    try:
        laps = session.laps
        if laps.empty:
            logger.warning("No lap data available. Skipping ingestion.")

            return lap_id_map
    except Exception as e:
        logger.warning(f"Error fetching lap data. Skipping ingestion. Error: {e}")

        return lap_id_map

    laps = laps.reset_index(drop=True)

    # Jolpica laps cache is only available for race sessions (session #5); use it when present
    # for more accurate lap times and positions, keyed by (jolpica_driver_id, lap_number).
    jolpica_lookup: dict[tuple[str, int], dict] = {}
    driver_number_to_jolpica_id: dict = {}
    if session.name == "Race":
        year = session.event.EventDate.year
        round_number = session.event.RoundNumber
        round_data = read_jolpica_cache_laps(year, round_number)
        if round_data:
            for key, value in round_data.items():
                if key in ("date", "time"):
                    continue
                try:
                    lap_num = int(key)
                except (ValueError, TypeError):
                    continue
                if not isinstance(value, list):
                    continue
                for entry in value:
                    driver_id = entry.get("driverId")
                    if not driver_id:
                        continue
                    driver_id = str(driver_id).lower()
                    t = entry.get("time")
                    time_ms = convert_to_milliseconds(t) if t else None
                    pos = entry.get("position")
                    jolpica_lookup[(driver_id, lap_num)] = {"time_ms": time_ms, "position": pos}
            for drv in laps["DriverNumber"].unique():
                try:
                    info = session.get_driver(drv)
                    did = info.get("DriverId") or info.get("Abbreviation")
                    if did and str(did) != "nan":
                        driver_number_to_jolpica_id[drv] = str(did).lower()
                except Exception:
                    pass
            if jolpica_lookup:
                logger.debug(
                    f"Using jolpica laps cache for race (year={year}, round={round_number}) "
                    f"with {len(jolpica_lookup)} lap entries."
                )

    lap_data_list = []
    for _, lap in laps.iterrows():
        lap_id = str(uuid.uuid4())
        driver_number = lap["DriverNumber"]
        driver_session_id = str(driver_session_map.get(driver_number))

        # Build mapping (driver_number, lap_number) -> lap_id so telemetry rows
        # can be linked to the correct lap without re-querying the database.
        try:
            lap_number_int = int(lap["LapNumber"])
            driver_number_int = int(driver_number)
            lap_id_map[(driver_number_int, lap_number_int)] = lap_id
        except Exception:
            lap_number_int = None
            # If parsing fails, we still insert the lap but won't be able to
            # map telemetry rows to it.
            logger.warning(f"Unable to map lap id for driver={driver_number}, lap={lap.get('LapNumber')}")

        lap_time_ms = convert_to_milliseconds(lap["LapTime"])
        position_val = validate_float(lap, "Position")
        if jolpica_lookup and driver_number_to_jolpica_id and lap_number_int is not None:
            jolpica_driver_id = driver_number_to_jolpica_id.get(driver_number)
            if jolpica_driver_id:
                lookup_key = (jolpica_driver_id, lap_number_int)
                if lookup_key in jolpica_lookup:
                    j = jolpica_lookup[lookup_key]
                    if j.get("time_ms") is not None:
                        lap_time_ms = j["time_ms"]
                    if j.get("position") is not None:
                        position_val = float(j["position"])

        lap_data = Lap(
            id=lap_id,
            session_time=convert_to_milliseconds(lap["Time"]),
            lap_time=lap_time_ms,
            lap_number=int(lap["LapNumber"]),
            stint=validate_float(lap, "Stint"),
            pitout_time=convert_to_milliseconds(lap["PitOutTime"]),
            pitin_time=convert_to_milliseconds(lap["PitInTime"]),
            sector1=convert_to_milliseconds(lap["Sector1Time"]),
            sector2=convert_to_milliseconds(lap["Sector2Time"]),
            sector3=convert_to_milliseconds(lap["Sector3Time"]),
            sector1_ts=convert_to_milliseconds(lap["Sector1SessionTime"]),
            sector2_ts=convert_to_milliseconds(lap["Sector2SessionTime"]),
            sector3_ts=convert_to_milliseconds(lap["Sector3SessionTime"]),
            speed_trap_sector1=(float(lap["SpeedI1"]) if pd.notnull(lap["SpeedI1"]) else None),
            speed_trap_sector2=(float(lap["SpeedI2"]) if pd.notnull(lap["SpeedI2"]) else None),
            speed_trap_fastest_lap=(float(lap["SpeedFL"]) if pd.notnull(lap["SpeedFL"]) else None),
            speed_trap_straight=(float(lap["SpeedST"]) if pd.notnull(lap["SpeedST"]) else None),
            is_personal_best=bool(lap["IsPersonalBest"]),
            compound="UNKNOWN",
            tyre_life=int(lap["TyreLife"]) if pd.notnull(lap["TyreLife"]) else None,
            fresh_tyre=bool(lap["FreshTyre"]) if pd.notnull(lap["FreshTyre"]) else None,
            lap_start_time=convert_to_milliseconds(lap["LapStartTime"]),
            lap_start_date=sanitize_date(lap["LapStartDate"]),
            track_status=lap["TrackStatus"],
            position=position_val,
            deleted=bool(lap["Deleted"]),
            deleted_reason=lap["DeletedReason"] if not pd.isnull(lap["DeletedReason"]) else None,
            fastf1_generated=bool(lap["FastF1Generated"]),
            is_accurate=bool(lap["IsAccurate"]),
            driver_session_id=driver_session_id,
        )

        # Set the compound value separately
        if not lap["Compound"] or lap["Compound"] == "nan" or lap["Compound"] == "None" or pd.isnull(lap["Compound"]):
            lap_data.compound = "UNKNOWN"
        else:
            try:
                lap_data.compound = lap["Compound"]
            except Exception:
                lap_data.compound = "UNKNOWN"

        lap_data_list.append(lap_data.model_dump())

    # bulk insert
    logger.info("Inserting laps data ...")
    try:
        insert_into_table(LAPS_TABLE, lap_data_list)
    except Exception as e:
        logger.error(f"Error inserting laps data: {e}")
        return lap_id_map
    logger.info("Laps data insert successful.")

    # Return in-memory mapping so callers can attach lap_id to telemetry rows.
    return lap_id_map


def insert_weather_data(session: fastf1.core.Session, session_id: str):
    """
    Insert weather data into the database.

    Args:
    - session: The session object containing weather data.
    - session_id: The ID of the session.
    """

    weather = session.weather_data
    if weather.empty:
        logger.error("No weather data available.")

        return
    weather = weather.reset_index(drop=True)

    weather_data_list = []
    for _, row in weather.iterrows():
        weather_data_id = str(uuid.uuid4())
        weather_data = Weather(
            id=weather_data_id,
            session_time=convert_to_milliseconds(row["Time"]),
            humidity=float(row["Humidity"]),
            track_temperature=float(row["TrackTemp"]),
            air_temperature=float(row["AirTemp"]),
            pressure=float(row["Pressure"]),
            rainfall=bool(row["Rainfall"]),
            wind_direction=int(row["WindDirection"]),
            wind_speed=float(row["WindSpeed"]),
            session_id=session_id,
        )
        weather_data_list.append(weather_data.model_dump())

    # bulk insert
    logger.info("Inserting weather data ...")
    try:
        insert_into_table(WEATHER_TABLE, weather_data_list)
    except Exception as e:
        logger.error(f"Error inserting weather data: {e}")
        return
    logger.info("Weather data insert successful.")


def clean_telemetry_chunk(tel_data, driver_session_id):
    """
    Helper to apply vectorized cleaning to a single driver's telemetry chunk.
    """

    # Vectorized cleaning on the chunk
    cleaned = tel_data.assign(
        date_iso=pd.to_datetime(tel_data["Date"], errors="coerce").dt.strftime("%Y-%m-%dT%H:%M:%S"),
        session_time_ms=tel_data["SessionTime"].dt.total_seconds() * 1000,
        time_ms=tel_data["Time"].dt.total_seconds() * 1000,
        source_sanitized=tel_data["Source"].replace({"nan": None, "": None, "None": None}),
        driver_ahead_str=tel_data["DriverAhead"].fillna("").astype(str),
        status_str=tel_data["Status"].fillna("").astype(str),
        dist_to_ahead=pd.to_numeric(tel_data["DistanceToDriverAhead"], errors="coerce"),
        dist=pd.to_numeric(tel_data["Distance"], errors="coerce"),
        rel_dist=pd.to_numeric(tel_data["RelativeDistance"], errors="coerce"),
        x_f=pd.to_numeric(tel_data["X"], errors="coerce"),
        y_f=pd.to_numeric(tel_data["Y"], errors="coerce"),
        z_f=pd.to_numeric(tel_data["Z"], errors="coerce"),
        speed_f=pd.to_numeric(tel_data["Speed"], errors="coerce"),
        drs_i=pd.to_numeric(tel_data["DRS"], errors="coerce").fillna(0).astype(int),
        rpm_i=pd.to_numeric(tel_data["RPM"], errors="coerce").round().astype("Int64"),
        gear_i=pd.to_numeric(tel_data["nGear"], errors="coerce").fillna(0).astype(int),
        throttle_f=pd.to_numeric(tel_data["Throttle"], errors="coerce"),
        brake_b=tel_data["Brake"].astype(bool),
        ds_id=driver_session_id,
    )

    # Reorder and select columns to match the DB schema exactly
    return cleaned[
        [
            "date_iso",
            "session_time_ms",
            "time_ms",
            "source_sanitized",
            "driver_ahead_str",
            "dist_to_ahead",
            "dist",
            "rel_dist",
            "x_f",
            "y_f",
            "z_f",
            "status_str",
            "speed_f",
            "drs_i",
            "rpm_i",
            "gear_i",
            "throttle_f",
            "brake_b",
            "ds_id",
        ]
    ]


def _copy_telemetry_frames(frames: Iterable[pd.DataFrame]) -> int:
    """
    Write telemetry data to the database using PostgreSQL COPY.

    The incoming frames must already have columns ordered as:
    date, session_time, time, source, driver_ahead,
    distance_to_driver_ahead, distance, relative_distance, x, y, z,
    status, speed, drs, rpm, gear, throttle, brake, driver_session_id, lap_id
    """

    conn = DatabaseConnection.get_connection()
    if conn is None:
        logger.error("Database connection is None. Cannot insert telemetry data via COPY.")
        return 0

    copy_sql = (
        f"COPY {TELEMETRY_TABLE} ("
        "date, session_time, time, source, driver_ahead, "
        "distance_to_driver_ahead, distance, relative_distance, x, y, z, "
        "status, speed, drs, rpm, gear, throttle, brake, driver_session_id, lap_id"
        ") FROM STDIN"
    )

    total_rows = 0

    try:
        with conn.cursor() as cur:
            with cur.copy(copy_sql) as copy:
                for frame in frames:
                    if frame is None or frame.empty:
                        continue
                    for row in frame.itertuples(index=False, name=None):
                        copy.write_row(row)
                        total_rows += 1
        conn.commit()
        return total_rows
    except Exception as e:
        conn.rollback()
        logger.error(f"COPY-based telemetry ingestion failed: {e}")
        raise


def insert_telemetry_data_streaming(session, driver_session_map: dict):
    """
    Streams telemetry driver-by-driver directly into PostgreSQL.
    Memory usage remains constant regardless of total row count.
    """

    if session.laps.empty:
        logger.warning("No lap data found.")
        return

    start_time = time.time()
    total_inserted = 0
    conn = DatabaseConnection.get_connection()

    if conn is None:
        logger.error("Database connection is None. Cannot insert telemetry data.")
        return

    # The SQL columns must match the order in clean_telemetry_chunk
    COPY_SQL = (
        f"COPY {TELEMETRY_TABLE} ("
        "date, session_time, time, source, driver_ahead, "
        "distance_to_driver_ahead, distance, relative_distance, x, y, z, "
        "status, speed, drs, rpm, gear, throttle, brake, driver_session_id"
        ") FROM STDIN"
    )

    try:
        with conn.cursor() as cur:
            # We open the COPY context ONCE for the whole session
            with cur.copy(COPY_SQL) as copy:
                for drv, laps_df in session.laps.groupby("DriverNumber"):
                    if drv not in driver_session_map:
                        logger.debug(f"Driver {drv} not in map, skipping.")
                        continue

                    try:
                        # 1. Fetch
                        tel_data = laps_df.get_telemetry()
                        if tel_data.empty:
                            continue

                        # 2. Clean (Vectorized on the driver chunk)
                        cleaned_df = clean_telemetry_chunk(tel_data, driver_session_map[drv])

                        # 3. Stream to DB
                        for row in cleaned_df.itertuples(index=False, name=None):
                            copy.write_row(row)

                        total_inserted += len(cleaned_df)
                        logger.debug(f"Streamed {len(cleaned_df)} rows for Driver {drv}")

                    except Exception as e:
                        logger.error(f"Error processing driver {drv}: {e}")

            conn.commit()

        duration = time.time() - start_time
        logger.info(f"Streaming complete. {total_inserted} rows in {duration:.2f}s")

    except Exception as e:
        if conn is not None:
            conn.rollback()
        logger.error(f"Streaming ingestion failed: {e}")
        raise e


def insert_telemetry_data_binning_streaming(
    session: fastf1.core.Session,
    driver_session_map: dict,
    lap_id_map: dict,
) -> None:
    """
    Streaming variant of binning-based telemetry ingestion.

    Processes telemetry driver-by-driver, assigns lap_id via binning using
    SessionTime and lap start times, and writes rows directly via COPY
    without accumulating all telemetry in memory.
    """

    all_laps = session.laps
    if all_laps.empty:
        logger.warning("No lap data found for any driver.")
        return

    conn = DatabaseConnection.get_connection()
    if conn is None:
        logger.error("Database connection is None. Cannot insert telemetry data.")
        return

    copy_sql = (
        f"COPY {TELEMETRY_TABLE} ("
        "date, session_time, time, source, driver_ahead, "
        "distance_to_driver_ahead, distance, relative_distance, x, y, z, "
        "status, speed, drs, rpm, gear, throttle, brake, driver_session_id, lap_id"
        ") FROM STDIN"
    )

    grouped = all_laps.groupby("DriverNumber")
    total_inserted = 0
    start_time = time.time()

    try:
        with conn.cursor() as cur:
            with cur.copy(copy_sql) as copy:
                for drv, laps_df in grouped:
                    try:
                        driver_number_int = int(drv)
                    except Exception:
                        logger.warning(f"Skipping driver {drv}; invalid DriverNumber.")
                        continue

                    drv_key = drv if drv in driver_session_map else str(drv)
                    if drv_key not in driver_session_map:
                        logger.warning(f"Driver {drv} not found in driver_session_map. Skipping.")
                        continue

                    driver_session_id = driver_session_map[drv_key]

                    # Fetch telemetry for all laps of this driver in one call.
                    try:
                        tel_data = laps_df.get_telemetry().reset_index(drop=True)
                    except Exception as e:
                        logger.warning(f"Skipping driver {drv}, unable to fetch telemetry. Error: {e}")
                        continue

                    if tel_data is None or tel_data.empty:
                        logger.warning(f"No telemetry rows for driver {drv}.")
                        continue

                    # Build per-lap start times and use pd.cut to assign LapNumber
                    drv_laps = laps_df.sort_values("LapNumber")
                    lap_starts_ms = drv_laps["Time"].apply(convert_to_milliseconds)
                    valid_mask = lap_starts_ms.notna()
                    lap_starts_ms = lap_starts_ms[valid_mask].astype(float)
                    lap_numbers = drv_laps.loc[valid_mask, "LapNumber"].astype(int).tolist()

                    if not lap_numbers:
                        logger.warning(f"No valid lap start times for driver {drv}; skipping telemetry mapping.")
                        continue

                    edges = lap_starts_ms.tolist()
                    last_edge = edges[-1]
                    edges.append(last_edge + 10 * 60_000)  # +10 minutes upper bound

                    try:
                        tel_session_ms = tel_data["SessionTime"].dt.total_seconds() * 1000
                        tel_lap_numbers = pd.cut(
                            tel_session_ms,
                            bins=edges,
                            labels=lap_numbers,
                            right=False,
                        )
                        tel_data = tel_data.copy()
                        tel_data["LapNumber"] = tel_lap_numbers.astype("Int64")
                    except Exception as e:
                        logger.warning(f"Failed to assign LapNumber for driver {drv} telemetry. Error: {e}")
                        continue

                    # Map LapNumber -> lap_id using the in-memory lap_id_map
                    def _map_lap_id(ln: pd._libs.missing.NAType | int | float) -> str | None:
                        if pd.isna(ln):
                            return None
                        try:
                            return lap_id_map.get((driver_number_int, int(ln)))
                        except Exception:
                            return None

                    tel_data["lap_id"] = tel_data["LapNumber"].apply(_map_lap_id)

                    tel_data = tel_data.copy()
                    tel_data["driver_session_id"] = driver_session_id

                    # Vectorized conversion and sanitization (same as binning bulk path)
                    tel_data = tel_data.assign(
                        date_iso=lambda df: pd.to_datetime(df["Date"], errors="coerce").dt.strftime(
                            "%Y-%m-%dT%H:%M:%S"
                        ),
                        session_time_ms=lambda df: df["SessionTime"].dt.total_seconds() * 1000,
                        time_ms=lambda df: df["Time"].dt.total_seconds() * 1000,
                        source_sanitized=lambda df: df["Source"].mask(
                            df["Source"].isnull() | (df["Source"] == "nan") | (df["Source"] == ""), None
                        ),
                        driver_ahead_str=lambda df: df["DriverAhead"].fillna("").astype(str),
                        status_str=lambda df: df["Status"].fillna("").astype(str),
                        distance_to_driver_ahead_float=lambda df: pd.to_numeric(
                            df["DistanceToDriverAhead"], errors="coerce"
                        ),
                        distance_float=lambda df: pd.to_numeric(df["Distance"], errors="coerce"),
                        relative_distance_float=lambda df: pd.to_numeric(df["RelativeDistance"], errors="coerce"),
                        x_float=lambda df: pd.to_numeric(df["X"], errors="coerce"),
                        y_float=lambda df: pd.to_numeric(df["Y"], errors="coerce"),
                        z_float=lambda df: pd.to_numeric(df["Z"], errors="coerce"),
                        speed_float=lambda df: pd.to_numeric(df["Speed"], errors="coerce"),
                        drs_int=lambda df: pd.to_numeric(df["DRS"], errors="coerce", downcast="integer"),
                        rpm_int=lambda df: pd.to_numeric(df["RPM"], errors="coerce").round().astype("Int64"),
                        gear_int=lambda df: pd.to_numeric(df["nGear"], errors="coerce", downcast="integer"),
                        throttle_float=lambda df: pd.to_numeric(df["Throttle"], errors="coerce"),
                        brake_bool=lambda df: df["Brake"].astype(bool),
                    )

                    lap_ids = tel_data["lap_id"].tolist() if "lap_id" in tel_data.columns else [None] * len(tel_data)

                    df_final = pd.DataFrame(
                        {
                            "date": tel_data["date_iso"],
                            "session_time": tel_data["session_time_ms"],
                            "time": tel_data["time_ms"],
                            "source": tel_data["source_sanitized"],
                            "driver_ahead": tel_data["driver_ahead_str"],
                            "distance_to_driver_ahead": tel_data["distance_to_driver_ahead_float"],
                            "distance": tel_data["distance_float"],
                            "relative_distance": tel_data["relative_distance_float"],
                            "x": tel_data["x_float"],
                            "y": tel_data["y_float"],
                            "z": tel_data["z_float"],
                            "status": tel_data["status_str"],
                            "speed": tel_data["speed_float"],
                            "drs": tel_data["drs_int"],
                            "rpm": tel_data["rpm_int"],
                            "gear": tel_data["gear_int"],
                            "throttle": tel_data["throttle_float"],
                            "brake": tel_data["brake_bool"],
                            "driver_session_id": tel_data["driver_session_id"],
                            "lap_id": lap_ids,
                        }
                    )

                    for row in df_final.itertuples(index=False, name=None):
                        copy.write_row(row)
                        total_inserted += 1

            conn.commit()

        duration = time.time() - start_time
        logger.info(f"Streaming (binning) complete. {total_inserted} rows in {duration:.2f}s")

    except Exception as e:
        if conn is not None:
            conn.rollback()
        logger.error(f"Streaming binning ingestion failed: {e}")
        raise e


def insert_telemetry_data_optimized(session, driver_session_map: dict):
    """
    Highly optimized telemetry ingestion using vectorized pandas operations
    and psycopg3's binary-efficient COPY protocol.
    """

    all_laps = session.laps
    if all_laps.empty:
        logger.warning("No lap data found for any driver.")
        return

    # 1. Collect all telemetry into a single list of DataFrames first
    # This avoids doing expensive cleaning operations in a loop
    telemetry_dfs = []
    for drv, laps_df in all_laps.groupby("DriverNumber"):
        try:
            if drv not in driver_session_map:
                continue

            tel_data = laps_df.get_telemetry()
            if not tel_data.empty:
                # Store the session ID now to vectorize mapping later
                tel_data["driver_session_id"] = driver_session_map[drv]
                telemetry_dfs.append(tel_data)
        except Exception as e:
            logger.warning(f"Unable to fetch telemetry for driver {drv}: {e}")

    if not telemetry_dfs:
        logger.warning("No telemetry data found.")
        return

    # 2. Combine all drivers into one master DataFrame
    # Vectorization is much faster on one large DF than many small ones
    df = pd.concat(telemetry_dfs, ignore_index=True)
    total_rows = len(df)
    logger.info(f"Cleaning {total_rows} rows of telemetry...")
    start_time = time.time()

    # 3. Vectorized Cleaning (No Python loops here)
    # We use .assign to keep the code readable but high-performance
    df = df.assign(
        date_iso=pd.to_datetime(df["Date"], errors="coerce").dt.strftime("%Y-%m-%dT%H:%M:%S"),
        session_time_ms=df["SessionTime"].dt.total_seconds() * 1000,
        time_ms=df["Time"].dt.total_seconds() * 1000,
        source_sanitized=df["Source"].replace({"nan": None, "": None, "None": None}),
        driver_ahead_str=df["DriverAhead"].fillna("").astype(str),
        status_str=df["Status"].fillna("").astype(str),
        # Numeric conversions
        dist_to_ahead=pd.to_numeric(df["DistanceToDriverAhead"], errors="coerce"),
        dist=pd.to_numeric(df["Distance"], errors="coerce"),
        rel_dist=pd.to_numeric(df["RelativeDistance"], errors="coerce"),
        x_f=pd.to_numeric(df["X"], errors="coerce"),
        y_f=pd.to_numeric(df["Y"], errors="coerce"),
        z_f=pd.to_numeric(df["Z"], errors="coerce"),
        speed_f=pd.to_numeric(df["Speed"], errors="coerce"),
        drs_i=pd.to_numeric(df["DRS"], errors="coerce").fillna(0).astype(int),
        rpm_i=pd.to_numeric(df["RPM"], errors="coerce").round().astype("Int64"),
        gear_i=pd.to_numeric(df["nGear"], errors="coerce").fillna(0).astype(int),
        throttle_f=pd.to_numeric(df["Throttle"], errors="coerce"),
        brake_b=df["Brake"].astype(bool),
    )

    # 4. Filter for columns exactly matching your DB schema
    # Order here must match the order in the COPY statement below
    final_cols = [
        "date_iso",
        "session_time_ms",
        "time_ms",
        "source_sanitized",
        "driver_ahead_str",
        "dist_to_ahead",
        "dist",
        "rel_dist",
        "x_f",
        "y_f",
        "z_f",
        "status_str",
        "speed_f",
        "drs_i",
        "rpm_i",
        "gear_i",
        "throttle_f",
        "brake_b",
        "driver_session_id",
    ]
    df_final = df[final_cols]

    # 5. Stream directly to DB
    # This replaces bulk_insert_telemetry_data(telemetry_records)
    try:
        conn = DatabaseConnection.get_connection()
        if conn is None:
            logger.error("Database connection is None. Cannot insert telemetry data.")
            return

        COPY_SQL = (
            f"COPY {TELEMETRY_TABLE} ("
            "date, session_time, time, source, driver_ahead, "
            "distance_to_driver_ahead, distance, relative_distance, x, y, z, "
            "status, speed, drs, rpm, gear, throttle, brake, driver_session_id"
            ") FROM STDIN"
        )

        with conn.cursor() as cur:
            with cur.copy(COPY_SQL) as copy:
                # itertuples(name=None) is the fastest way to iterate a DF for psycopg
                for row in df_final.itertuples(index=False, name=None):
                    copy.write_row(row)
            conn.commit()

        logger.info(f"Successfully ingested {total_rows} rows in {time.time() - start_time:.2f}s")

    except Exception as e:
        if conn is not None:
            conn.rollback()
        logger.error(f"Telemetry ingestion failed: {e}")
        raise e


def _insert_telemetry_data_binning_impl(
    session: fastf1.core.Session,
    driver_session_map: dict,
    lap_id_map: dict,
    use_copy: bool,
) -> None:
    """
    Insert telemetry data into the database using a binning strategy.

    Args:
    - session: The session object containing telemetry data.
    - driver_session_map: A dictionary mapping driver numbers to driver session IDs.
    - lap_id_map: A dictionary mapping (driver_number, lap_number) to lap_id.
    - use_copy: If True, use COPY-based ingestion instead of JSON bulk inserts.
    """

    all_laps = session.laps
    if all_laps.empty:
        logger.warning("No lap data found for any driver.")
        return

    # Group laps by driver and fetch telemetry data for each driver in one go.
    # We then assign lap numbers and lap_ids in a vectorized way using
    # SessionTime and the per-driver lap start times.
    grouped = all_laps.groupby("DriverNumber")

    telemetry_dfs: list[tuple[int, pd.DataFrame]] = []
    total_rows = 0

    for drv, laps_df in grouped:
        try:
            driver_number_int = int(drv)
        except Exception:
            logger.warning(f"Skipping driver {drv}; invalid DriverNumber.")
            continue

        # Fetch telemetry for all laps of this driver in one call.
        try:
            tel_data = laps_df.get_telemetry().reset_index(drop=True)
        except Exception as e:
            logger.warning(f"Skipping driver {drv}, unable to fetch telemetry. Error: {e}")
            continue

        if tel_data is None or tel_data.empty:
            logger.warning(f"No telemetry rows for driver {drv}.")
            continue

        # Build per-lap start times and use pd.cut to assign LapNumber to each
        # telemetry row based on SessionTime.
        drv_laps = laps_df.sort_values("LapNumber")
        # Lap start times in milliseconds
        lap_starts_ms = drv_laps["Time"].apply(convert_to_milliseconds)
        # Filter out laps without a valid start time
        valid_mask = lap_starts_ms.notna()
        lap_starts_ms = lap_starts_ms[valid_mask].astype(float)
        lap_numbers = drv_laps.loc[valid_mask, "LapNumber"].astype(int).tolist()

        if not lap_numbers:
            logger.warning(f"No valid lap start times for driver {drv}; skipping telemetry mapping.")
            continue

        # Build bin edges: [start_1, start_2, ..., start_n, last_start + large_delta]
        # so that each telemetry sample falls into exactly one lap bin.
        edges = lap_starts_ms.tolist()
        last_edge = edges[-1]
        edges.append(last_edge + 10 * 60_000)  # +10 minutes as a generous upper bound

        try:
            # Convert SessionTime to milliseconds
            tel_session_ms = tel_data["SessionTime"].dt.total_seconds() * 1000
            tel_lap_numbers = pd.cut(
                tel_session_ms,
                bins=edges,
                labels=lap_numbers,
                right=False,
            )
            tel_data = tel_data.copy()
            tel_data["LapNumber"] = tel_lap_numbers.astype("Int64")
        except Exception as e:
            logger.warning(f"Failed to assign LapNumber for driver {drv} telemetry. Error: {e}")
            continue

        # Map LapNumber -> lap_id using the in-memory lap_id_map
        def _map_lap_id(ln: pd._libs.missing.NAType | int | float) -> str | None:
            if pd.isna(ln):
                return None
            try:
                return lap_id_map.get((driver_number_int, int(ln)))
            except Exception:
                return None

        tel_data["lap_id"] = tel_data["LapNumber"].apply(_map_lap_id)

        telemetry_dfs.append((driver_number_int, tel_data))
        total_rows += len(tel_data)

    if total_rows == 0:
        logger.warning("No telemetry data found for any driver.")
        return

    logger.info(f"Inserting telemetry data - {total_rows} rows ...")
    start_time = time.time()
    inserted_rows = 0
    telemetry_records: list[dict] = []
    frames_for_copy: list[pd.DataFrame] = []

    for drv, tel_data in telemetry_dfs:
        # driver_session_map keys are driver numbers as in FastF1 (often strings)
        drv_key = drv if drv in driver_session_map else str(drv)
        if drv_key not in driver_session_map:
            logger.error(f"Driver {drv} not found in driver_session_map.")
            continue

        driver_session_id = driver_session_map[drv_key]
        tel_data = tel_data.copy()
        tel_data["driver_session_id"] = driver_session_id

        # Vectorized conversion and sanitization
        tel_data = tel_data.assign(
            # Convert "Date" (which can be NaT, null, or "nan") to ISO strings
            date_iso=lambda df: pd.to_datetime(df["Date"], errors="coerce").dt.strftime("%Y-%m-%dT%H:%M:%S"),
            # Convert times in numeric columns; invalid values become NaN
            session_time_ms=lambda df: df["SessionTime"].dt.total_seconds() * 1000,
            time_ms=lambda df: df["Time"].dt.total_seconds() * 1000,
            # Sanitize "Source" column: if null, "nan", or empty then set to None
            source_sanitized=lambda df: df["Source"].mask(
                df["Source"].isnull() | (df["Source"] == "nan") | (df["Source"] == ""), None
            ),
            # Other string fields – default to empty string if NaN
            driver_ahead_str=lambda df: df["DriverAhead"].fillna("").astype(str),
            status_str=lambda df: df["Status"].fillna("").astype(str),
            # Numeric conversions – invalid values become NaN
            distance_to_driver_ahead_float=lambda df: pd.to_numeric(df["DistanceToDriverAhead"], errors="coerce"),
            distance_float=lambda df: pd.to_numeric(df["Distance"], errors="coerce"),
            relative_distance_float=lambda df: pd.to_numeric(df["RelativeDistance"], errors="coerce"),
            x_float=lambda df: pd.to_numeric(df["X"], errors="coerce"),
            y_float=lambda df: pd.to_numeric(df["Y"], errors="coerce"),
            z_float=lambda df: pd.to_numeric(df["Z"], errors="coerce"),
            speed_float=lambda df: pd.to_numeric(df["Speed"], errors="coerce"),
            drs_int=lambda df: pd.to_numeric(df["DRS"], errors="coerce", downcast="integer"),
            # Round the RPM value before converting to a nullable integer to avoid decimals in the output.
            rpm_int=lambda df: pd.to_numeric(df["RPM"], errors="coerce").round().astype("Int64"),
            gear_int=lambda df: pd.to_numeric(df["nGear"], errors="coerce", downcast="integer"),
            throttle_float=lambda df: pd.to_numeric(df["Throttle"], errors="coerce"),
            # Convert Brake to boolean – note that .astype(bool) coerces non-zero/True values properly.
            brake_bool=lambda df: df["Brake"].astype(bool),
        )

        # lap_id is already attached per row from the per-lap iteration above.
        lap_ids = tel_data["lap_id"].tolist() if "lap_id" in tel_data.columns else [None] * len(tel_data)

        # Assemble final dataframe with column names matching the Telemetry model
        df_final = pd.DataFrame(
            {
                "date": tel_data["date_iso"],
                "session_time": tel_data["session_time_ms"],
                "time": tel_data["time_ms"],
                "source": tel_data["source_sanitized"],
                "driver_ahead": tel_data["driver_ahead_str"],
                "distance_to_driver_ahead": tel_data["distance_to_driver_ahead_float"],
                "distance": tel_data["distance_float"],
                "relative_distance": tel_data["relative_distance_float"],
                "x": tel_data["x_float"],
                "y": tel_data["y_float"],
                "z": tel_data["z_float"],
                "status": tel_data["status_str"],
                "speed": tel_data["speed_float"],
                "drs": tel_data["drs_int"],
                "rpm": tel_data["rpm_int"],
                "gear": tel_data["gear_int"],
                "throttle": tel_data["throttle_float"],
                "brake": tel_data["brake_bool"],
                "driver_session_id": tel_data["driver_session_id"],
                "lap_id": lap_ids,
            }
        )

        if use_copy:
            frames_for_copy.append(df_final)
        else:
            telemetry_records.extend(df_final.to_dict(orient="records"))

            if len(telemetry_records) >= TELEMETRY_DATA_UPLOAD_BATCH_SIZE:
                bulk_insert_telemetry_data(telemetry_records)
                inserted_rows += len(telemetry_records)
                logger.debug(f"{inserted_rows}/{total_rows} rows inserted.")
                telemetry_records = []

    if use_copy:
        copied_rows = _copy_telemetry_frames(frames_for_copy)
        logger.info(f"Telemetry data insert successful via COPY. {copied_rows} rows written.")
        time_taken = time.time() - start_time
        logger.info(f"Telemetry data inserted in {time_taken:.2f} seconds")
        return

    if telemetry_records:
        bulk_insert_telemetry_data(telemetry_records)
        inserted_rows += len(telemetry_records)
        logger.debug(f"{inserted_rows}/{total_rows} rows inserted.")

    logger.info("Telemetry data insert successful.")
    time_taken = time.time() - start_time
    logger.info(f"Telemetry data inserted in {time_taken:.2f} seconds")


def insert_telemetry_data_binning(
    session: fastf1.core.Session,
    driver_session_map: dict,
    lap_id_map: dict,
) -> None:
    """
    Public wrapper for binning-based telemetry ingestion using JSON bulk inserts.
    """

    _insert_telemetry_data_binning_impl(session, driver_session_map, lap_id_map, use_copy=False)


def insert_telemetry_data_binning_copy(
    session: fastf1.core.Session,
    driver_session_map: dict,
    lap_id_map: dict,
) -> None:
    """
    Public wrapper for binning-based telemetry ingestion using COPY.
    """

    _insert_telemetry_data_binning_impl(session, driver_session_map, lap_id_map, use_copy=True)


def _insert_telemetry_data_per_lap_impl(
    session: fastf1.core.Session,
    driver_session_map: dict,
    lap_id_map: dict,
    use_copy: bool,
) -> None:
    """
    Insert telemetry data into the database using a per-lap approach.

    This strategy fetches telemetry lap by lap instead of all at once,
    which may provide better memory management and more direct lap linking.

    Args:
    - session: The session object containing telemetry data.
    - driver_session_map: A dictionary mapping driver numbers to driver session IDs.
    - lap_id_map: A dictionary mapping (driver_number, lap_number) to lap_id.
    - use_copy: If True, use COPY-based ingestion instead of JSON bulk inserts.
    """

    all_laps = session.laps
    if all_laps.empty:
        logger.warning("No lap data found for any driver.")
        return

    # Group laps by driver
    grouped = all_laps.groupby("DriverNumber")

    total_rows = 0
    telemetry_records: list[dict] = []
    frames_for_copy: list[pd.DataFrame] = []
    start_time = time.time()

    for drv, laps_df in grouped:
        try:
            driver_number_int = int(drv)
        except Exception:
            logger.warning(f"Skipping driver {drv}; invalid DriverNumber.")
            continue

        # Get driver session ID
        drv_key = drv if drv in driver_session_map else str(drv)
        if drv_key not in driver_session_map:
            logger.warning(f"Driver {drv} not found in driver_session_map. Skipping.")
            continue

        driver_session_id = driver_session_map[drv_key]

        # Iterate through each lap for this driver and fetch telemetry individually
        for _, lap_row in laps_df.iterrows():
            lap_number = None
            try:
                lap_number = int(lap_row["LapNumber"])

                # FastF1 Lap objects have get_telemetry() method directly
                # Try to call it on the lap_row itself (which is a Lap object or Series)
                try:
                    tel_data = lap_row.get_telemetry()
                except (AttributeError, TypeError):
                    # If that fails, try to access via 'obj' column
                    if "obj" in lap_row.index:
                        lap_obj = lap_row["obj"]
                        tel_data = lap_obj.get_telemetry()
                    else:
                        logger.debug(
                            f"Cannot get telemetry for driver {drv}, lap {lap_number}. Lap object structure unknown."
                        )
                        continue

                if tel_data is None or tel_data.empty:
                    logger.warning(f"No telemetry for driver {drv}, lap {lap_number}")
                    continue

                # Reset index to convert MultiIndex to regular columns
                tel_data = tel_data.reset_index(drop=True).copy()

                # Get lap_id from the map
                lap_id = lap_id_map.get((driver_number_int, lap_number))
                if not lap_id:
                    logger.debug(f"No lap_id found for driver {drv}, lap {lap_number}")

                tel_data["driver_session_id"] = driver_session_id
                tel_data["lap_id"] = lap_id  # Can be None if not found in map

                # Vectorized conversion and sanitization
                tel_data = tel_data.assign(
                    # Convert "Date" (which can be NaT, null, or "nan") to ISO strings
                    date_iso=lambda df: pd.to_datetime(df["Date"], errors="coerce").dt.strftime("%Y-%m-%dT%H:%M:%S"),
                    # Convert times in numeric columns; invalid values become NaN
                    session_time_ms=lambda df: df["SessionTime"].dt.total_seconds() * 1000,
                    time_ms=lambda df: df["Time"].dt.total_seconds() * 1000,
                    # Sanitize "Source" column: if null, "nan", or empty then set to None
                    source_sanitized=lambda df: df["Source"].mask(
                        df["Source"].isnull() | (df["Source"] == "nan") | (df["Source"] == ""), None
                    ),
                    # Other string fields – default to empty string if NaN
                    driver_ahead_str=lambda df: df["DriverAhead"].fillna("").astype(str),
                    status_str=lambda df: df["Status"].fillna("").astype(str),
                    # Numeric conversions – invalid values become NaN
                    distance_to_driver_ahead_float=lambda df: pd.to_numeric(
                        df["DistanceToDriverAhead"], errors="coerce"
                    ),
                    distance_float=lambda df: pd.to_numeric(df["Distance"], errors="coerce"),
                    relative_distance_float=lambda df: pd.to_numeric(df["RelativeDistance"], errors="coerce"),
                    x_float=lambda df: pd.to_numeric(df["X"], errors="coerce"),
                    y_float=lambda df: pd.to_numeric(df["Y"], errors="coerce"),
                    z_float=lambda df: pd.to_numeric(df["Z"], errors="coerce"),
                    speed_float=lambda df: pd.to_numeric(df["Speed"], errors="coerce"),
                    drs_int=lambda df: pd.to_numeric(df["DRS"], errors="coerce", downcast="integer"),
                    # Round the RPM value before converting to a nullable integer
                    rpm_int=lambda df: pd.to_numeric(df["RPM"], errors="coerce").round().astype("Int64"),
                    gear_int=lambda df: pd.to_numeric(df["nGear"], errors="coerce", downcast="integer"),
                    throttle_float=lambda df: pd.to_numeric(df["Throttle"], errors="coerce"),
                    # Convert Brake to boolean
                    brake_bool=lambda df: df["Brake"].astype(bool),
                )

                # Assemble final dataframe with column names matching the Telemetry model
                df_final = pd.DataFrame(
                    {
                        "date": tel_data["date_iso"],
                        "session_time": tel_data["session_time_ms"],
                        "time": tel_data["time_ms"],
                        "source": tel_data["source_sanitized"],
                        "driver_ahead": tel_data["driver_ahead_str"],
                        "distance_to_driver_ahead": tel_data["distance_to_driver_ahead_float"],
                        "distance": tel_data["distance_float"],
                        "relative_distance": tel_data["relative_distance_float"],
                        "x": tel_data["x_float"],
                        "y": tel_data["y_float"],
                        "z": tel_data["z_float"],
                        "status": tel_data["status_str"],
                        "speed": tel_data["speed_float"],
                        "drs": tel_data["drs_int"],
                        "rpm": tel_data["rpm_int"],
                        "gear": tel_data["gear_int"],
                        "throttle": tel_data["throttle_float"],
                        "brake": tel_data["brake_bool"],
                        "driver_session_id": tel_data["driver_session_id"],
                        "lap_id": tel_data["lap_id"],
                    }
                )

                if use_copy:
                    frames_for_copy.append(df_final)
                else:
                    telemetry_records.extend(df_final.to_dict(orient="records"))
                    total_rows += len(df_final)

                    # Batch insert when we reach the threshold
                    if len(telemetry_records) >= TELEMETRY_DATA_UPLOAD_BATCH_SIZE:
                        bulk_insert_telemetry_data(telemetry_records)
                        logger.debug(f"{len(telemetry_records)} rows inserted (batch).")
                        telemetry_records = []

            except KeyError as e:
                logger.warning(f"KeyError for driver {drv}, lap {lap_number}: {e}")
                continue
            except AttributeError as e:
                logger.warning(f"AttributeError for driver {drv}, lap {lap_number}: {e}")
                continue
            except Exception as e:
                logger.warning(f"Unexpected error for driver {drv}, lap {lap_number}: {type(e).__name__}: {e}")
                continue

    if use_copy:
        copied_rows = _copy_telemetry_frames(frames_for_copy)
        if copied_rows == 0:
            logger.warning("No telemetry data inserted via COPY.")
            return
        logger.info("Telemetry data insert successful via COPY.")
        time_taken = time.time() - start_time
        logger.info(f"Telemetry data inserted ({copied_rows} rows) in {time_taken:.2f} seconds")
        return

    # Insert remaining records
    if telemetry_records:
        bulk_insert_telemetry_data(telemetry_records)
        logger.debug(f"{len(telemetry_records)} rows inserted (final batch).")

    if total_rows == 0:
        logger.warning("No telemetry data inserted.")
        return

    logger.info("Telemetry data insert successful.")
    time_taken = time.time() - start_time
    logger.info(f"Telemetry data inserted ({total_rows} rows) in {time_taken:.2f} seconds")


def insert_telemetry_data_per_lap(
    session: fastf1.core.Session,
    driver_session_map: dict,
    lap_id_map: dict,
) -> None:
    """
    Public wrapper for per-lap telemetry ingestion using JSON bulk inserts.
    """

    _insert_telemetry_data_per_lap_impl(session, driver_session_map, lap_id_map, use_copy=False)


def insert_telemetry_data_per_lap_copy(
    session: fastf1.core.Session,
    driver_session_map: dict,
    lap_id_map: dict,
) -> None:
    """
    Public wrapper for per-lap telemetry ingestion using COPY.
    """

    _insert_telemetry_data_per_lap_impl(session, driver_session_map, lap_id_map, use_copy=True)


def insert_telemetry_data_per_lap_streaming(
    session: fastf1.core.Session,
    driver_session_map: dict,
    lap_id_map: dict,
) -> None:
    """
    Streaming variant of per-lap telemetry ingestion.

    This reuses the per-lap implementation but writes via COPY in a
    chunked fashion using the shared COPY helper to keep memory bounded.
    """

    _insert_telemetry_data_per_lap_impl(session, driver_session_map, lap_id_map, use_copy=True)


def delete_telemetry_data_for_year(year: int) -> bool:
    """
    Deletes all telemetry data for a given year.

    Args:
    - year: The year to delete data for.
    """

    conn = DatabaseConnection.get_connection()
    if conn is None:
        logger.error("Database connection not available.")
        return False

    logger.info(f"Deleting telemetry data for year {year} ...")
    deletion_start_time = time.time()
    try:
        with conn.cursor() as cursor:
            # Delete in chunks (per session) to avoid one massive transaction for a full year.
            cursor.execute(
                """
                SELECT s.id
                FROM sessions s
                JOIN events e ON s.event_id = e.id
                WHERE e.year = %s
                ORDER BY s.id
                """,
                (year,),
            )
            session_ids = [row[0] for row in cursor.fetchall()]

            if not session_ids:
                logger.warning(f"No data found for year {year}.")
                return False

            total_deleted = 0
            logger.warning(f"Deleting telemetry for {len(session_ids)} sessions in year {year}...")

            for idx, session_id in enumerate(session_ids, start=1):
                session_delete_start_time = time.time()
                logger.warning(f"[{idx}/{len(session_ids)}] Deleting telemetry for session {session_id}...")
                cursor.execute(
                    """
                    DELETE FROM telemetry t
                    USING driver_sessions ds
                    WHERE t.driver_session_id = ds.id
                      AND ds.session_id = %s
                    """,
                    (session_id,),
                )
                deleted = cursor.rowcount
                total_deleted += deleted
                conn.commit()
                session_delete_duration = time.time() - session_delete_start_time
                logger.warning(
                    f"[{idx}/{len(session_ids)}] Deleted {deleted} telemetry rows for session {session_id}. "
                    f"Duration: {session_delete_duration:.2f} seconds."
                )

            total_duration = time.time() - deletion_start_time
            logger.info(
                f"Successfully deleted {total_deleted} telemetry rows for year {year}. "
                f"Total duration: {total_duration:.2f} seconds."
            )
            return True
    except Exception as e:
        total_duration = time.time() - deletion_start_time
        if conn is not None:
            conn.rollback()
        logger.error(f"Error deleting telemetry data for year {year} after {total_duration:.2f} seconds. Error: {e}")
        return False


def insert_track_status(session: fastf1.core.Session, session_id: str):
    """
    Insert track status data into the database.

    Args:
    - session: The session object containing track status data.
    - session_id: The ID of the session.
    """

    if session.track_status.empty:
        logger.warning("No track status data available.")

        return

    track_status_list = []
    for _, status in session.track_status.iterrows():
        track_status_id = str(uuid.uuid4())
        track_status_data = TrackStatus(
            id=track_status_id,
            session_time=convert_to_milliseconds(status["Time"]),
            status=status["Status"],
            message=status["Message"],
            session_id=session_id,
        )
        track_status_list.append(track_status_data.model_dump())

    # bulk insert
    logger.info("Inserting track status data ...")
    try:
        insert_into_table(TRACK_STATUS_TABLE, track_status_list)
    except Exception as e:
        logger.error(f"Error inserting track status data: {e}")
        return
    logger.info("Track status data insert successful.")


def insert_race_control_messages(session: fastf1.core.Session, session_id: str):
    """
    Inserts race control messages into the database.

    Args:
    - session: The session data containing race control messages.
    - session_id: The ID of the session.
    """

    if session.race_control_messages.empty:
        logger.warning("No race control messages available.")

        return

    race_control_messages_list = []
    for _, message in session.race_control_messages.iterrows():
        race_control_message_id = str(uuid.uuid4())
        flag = message.get("Flag", None)
        if flag is not None:
            flag = str(flag).strip().replace(" ", "_")

        race_control_message = RaceControlMessage(
            id=race_control_message_id,
            time=sanitize_date(message["Time"]),
            category=message.get("Category", None),
            message=message["Message"],
            status=message.get("Status", None),
            flag=flag,
            scope=message.get("Scope", None),
            sector=validate_float(message, "Sector"),
            racing_number=message.get("RacingNumber", None),
            session_id=session_id,
        )
        race_control_messages_list.append(race_control_message.model_dump())

    # bulk insert
    logger.info("Inserting race control messages ...")
    try:
        insert_into_table("race_control_messages", race_control_messages_list)
    except Exception as e:
        logger.error(f"Error inserting race control messages: {e}")
        return
    logger.info("Race control messages insert successful.")


def insert_event_schedule(years: list[int], all: bool) -> bool:
    """
    Insert event schedule data for all years into the database.

    Args:
    - years: A list of years for which event schedule data is to be inserted.

    Returns:
    - True if the operation is successful, False otherwise.
    """

    logger.info(f"Inserting event schedule data for {years} ...")

    if all:
        years = list(range(MIN_YEAR, MAX_YEAR + 1))

    for year in years:
        # Check if schedule data already exists for this year
        try:
            existing_schedule = find_in_table(SCHEDULE_TABLE, year=year)
            if existing_schedule and len(existing_schedule) > 0:
                logger.warning(f"Event schedule data for year {year} already exists. Skipping ingestion.")
                continue
        except Exception as e:
            logger.error(f"Error checking existing schedule data for year {year}. Error: {e}")
            # Continue with ingestion if check fails
            pass

        try:
            event_schedule = fastf1.get_event_schedule(year=year, include_testing=False)
            if event_schedule.empty:
                logger.warning(f"No event schedule data available for {year}.")
                continue

        except Exception as e:
            logger.error(f"Error fetching event schedule. Error: {e}")
            return False

        event_schedule_list = []
        for _, event in event_schedule.iterrows():
            event_id = str(uuid.uuid4())
            round_number = int(event["RoundNumber"])

            # Get latitude and longitude from Jolpica cache
            latitude = None
            longitude = None
            try:
                jolpica_circuit_data = get_jolpica_circuit_data(year, round_number)
                if jolpica_circuit_data and "location" in jolpica_circuit_data:
                    latitude = jolpica_circuit_data["location"].get("lat")
                    longitude = jolpica_circuit_data["location"].get("long")
            except Exception as e:
                logger.warning(
                    f"Failed to fetch circuit lat/long from Jolpica cache for year {year}, round {round_number}: {e}"
                )

            event_data = Schedule(
                id=event_id,
                round_number=round_number,
                year=year,
                country=remove_accents(str(event["Country"])),
                location=remove_accents(str(event["Location"])),
                official_event_name=remove_accents(str(event["OfficialEventName"])),
                event_date=sanitize_date(event["EventDate"]),
                event_name=remove_accents(str(event["EventName"])),
                event_format=event["EventFormat"],
                session1=sanitize_session_name(event["Session1"]),
                session1_date=sanitize_date(event["Session1Date"]),
                session1_date_utc=sanitize_date(event["Session1DateUtc"]),
                session2=sanitize_session_name(event["Session2"]),
                session2_date=sanitize_date(event["Session2Date"]),
                session2_date_utc=sanitize_date(event["Session2DateUtc"]),
                session3=sanitize_session_name(event["Session3"]),
                session3_date=sanitize_date(event["Session3Date"]),
                session3_date_utc=sanitize_date(event["Session3DateUtc"]),
                session4=sanitize_session_name(event["Session4"]),
                session4_date=sanitize_date(event["Session4Date"]),
                session4_date_utc=sanitize_date(event["Session4DateUtc"]),
                session5=sanitize_session_name(event["Session5"]),
                session5_date=sanitize_date(event["Session5Date"]),
                session5_date_utc=sanitize_date(event["Session5DateUtc"]),
                f1_api_support=event["F1ApiSupport"],
                latitude=latitude,
                longitude=longitude,
            )
            event_schedule_list.append(event_data.model_dump())

        # bulk upsert
        try:
            upsert_into_table(SCHEDULE_TABLE, event_schedule_list)
        except Exception as e:
            logger.error(f"Error inserting event schedule data for year {year}: {e}")
            return False
    logger.info(f"Event schedule data insert successful for {years}.")
    return True


def _filter_session_results(session: fastf1.core.Session, results: pd.DataFrame) -> pd.DataFrame:
    """
    Filter session results to exclude problematic driver entries based on known issues.

    Args:
    - session: The session object containing event and session information.
    - results: The results DataFrame to filter.

    Returns:
    - filtered_results: The filtered DataFrame with problematic entries removed.
    """

    filtered_results = results.copy()

    # https://slicktelemetry.youtrack.cloud/issue/PUES-75
    # Filter out drivers having "None None" as their full name from year 2023 gp 11 session 1
    if session.event.EventDate.year == 2023 and session.event.RoundNumber == 11 and session.name == "Practice 1":
        filtered_results = filtered_results[filtered_results["FullName"] != "None None"]

    # https://slicktelemetry.youtrack.cloud/issue/PUES-75
    # Filter out Sergio Perez from year 2020 gp 4 session 1 using his full name
    if session.event.EventDate.year == 2020 and session.event.RoundNumber == 4 and session.name == "Practice 1":
        filtered_results = filtered_results[filtered_results["FullName"] != "Sergio Perez"]

    # https://slicktelemetry.youtrack.cloud/issue/PUES-132
    # Filter out drivers having "None None" as their full name from year 2025 gp 16 session 1
    if session.event.EventDate.year == 2025 and session.event.RoundNumber == 16 and session.name == "Practice 1":
        filtered_results = filtered_results[filtered_results["FullName"] != "None None"]

    return filtered_results
