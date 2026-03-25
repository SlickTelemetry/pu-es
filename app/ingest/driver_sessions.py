from __future__ import annotations

import uuid

import fastf1.core
from loguru import logger

from app.models import Driver, DriverSession
from app.utils.constants import DRIVER_SESSIONS_TABLE, DRIVERS_TABLE, SESSIONS_TABLE
from app.utils.db_clients import SupabaseClient
from app.utils.utils import find_in_table, insert_into_table, remove_accents, update_table, upsert_driver

from .common import _filter_session_results
from .constructors import _get_override_ergast_id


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

        # https://slicktelemetry.atlassian.net/browse/PUES-95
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

        # https://slicktelemetry.atlassian.net/browse/PUES-100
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


__all__ = ["insert_drivers_and_sessions", "update_driver_sessions_with_constructor"]
