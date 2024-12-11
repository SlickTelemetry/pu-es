import logging
import os
import time
from typing import List, Optional, Union

import fastf1
import fastf1.logger

from app.utils.constants import FASTF1_CACHE_DIR, SESSIONS_TABLE
from app.utils.db_clients import DatabaseConnection
from app.utils.ingest_helpers import (
    insert_circuit_data,
    insert_constructors,
    insert_drivers_and_sessions,
    insert_event_data,
    insert_laps_data,
    insert_race_control_messages,
    insert_results,
    insert_session_data,
    insert_telemetry_data,
    insert_track_status,
    insert_weather_data,
    load_session_data,
    update_driver_sessions_with_constructor,
)
from app.utils.logger import logger
from app.utils.utils import delete_session_data, find_in_table, working_state


def main(
    year: Union[int, List[int]],
    grand_prix: Optional[Union[int, List[int]]] = None,
    session_number: Optional[Union[int, List[int]]] = None,
    cache_only: bool = False,
    force_update: bool = False,
):
    """
    Populates data for a specific session, weekend, or season based on the provided arguments.

    Args:
    - year: The year or list of years for the data to be populated.
    - grand_prix: The number or list of Grand Prix.
      If not provided, data will be populated for all Grands Prix in the given year(s).
    - session_number: The number or list of session numbers.
      If not provided, data will be populated for all sessions in the given Grand Prix.
    - cache_only: If True, only the Fast-F1 cache will be populated. Default is False.
    """

    def process_session(session: fastf1.core.Session):
        """
        Processes the given session data and inserts it into the respective database tables.

        Args:
        - session: The session data to be processed.
        """

        if session is not None:
            # Check if the session is already in the database
            existing_session = find_in_table(SESSIONS_TABLE, "date", session.date.tz_localize("UTC").isoformat())
            if existing_session and len(existing_session) > 0:
                if force_update:
                    # Retrieve session_id from the database
                    session_id = existing_session[0]["id"]
                    # Delete existing session data
                    delete_session_data(session_id)
                else:
                    logger.warning(f"Session {session.name} already exists in the database. Skipping ingestion.")
                    return

            # Insert data into 'events' table
            event_id = insert_event_data(session)

            # Insert data into 'circuits' table
            circuit_id = insert_circuit_data(session)

            # Insert data into 'sessions' table
            session_id = insert_session_data(session, event_id, circuit_id)

            # Insert drivers and driver_sessions
            driver_map, driver_session_map = insert_drivers_and_sessions(session, session_id)

            # Insert constructors and update driver_sessions
            constructor_map = insert_constructors(session)
            update_driver_sessions_with_constructor(session, session_id, driver_map, constructor_map)

            # Insert results data
            insert_results(session, driver_session_map)

            # Insert laps data
            insert_laps_data(session, driver_session_map)

            # Insert weather data
            insert_weather_data(session, session_id)

            # Insert telemetry data
            insert_telemetry_data(session, driver_session_map)

            # Insert track status data
            insert_track_status(session, session_id)

            # Insert race control messages
            insert_race_control_messages(session, session_id)

    def process_grand_prix_year(
        year: int, grand_prix: Optional[Union[int, List[int]]], session_number: Optional[Union[int, List[int]]]
    ):
        """
        Handles processing for a specific year, grand prix, and session.

        Args:
        - year: The year of the data to process.
        - grand_prix: Grand Prix number or list of numbers.
        - session_number: Session number or list of numbers.
        """

        if grand_prix:
            # Process specific grand prix or a list of grand prix
            if isinstance(grand_prix, list):
                for gp in grand_prix:
                    process_sessions_for_grand_prix(year, gp, session_number)
            else:
                process_sessions_for_grand_prix(year, grand_prix, session_number)
        else:
            # Process all grand prix for the year
            event_schedule = fastf1.get_event_schedule(year, include_testing=False)
            for gp in range(1, len(event_schedule) + 1):
                process_sessions_for_grand_prix(year, gp, session_number)

    def process_sessions_for_grand_prix(year: int, grand_prix: int, session_number: Optional[Union[int, List[int]]]):
        """
        Processes sessions for a specific grand prix and session number or all sessions.

        Args:
        - year: The year of the data.
        - grand_prix: The number of the Grand Prix.
        - session_number: Session number or list of session numbers.
        """

        if session_number:
            # Process specific session(s)
            if isinstance(session_number, list):
                for session_num in session_number:
                    session = load_session_data(year, grand_prix, session_num)
                    if not cache_only:
                        process_session(session)
            else:
                session = load_session_data(year, grand_prix, session_number)
                if not cache_only:
                    process_session(session)
        else:
            # Process all sessions (1 to 5) for the grand prix
            for session_num in range(1, 6):
                session = load_session_data(year, grand_prix, session_num)
                if not cache_only:
                    process_session(session)

    # Check if database is connected
    if DatabaseConnection.get_connection() is None:
        exit(1)

    # Check if database access is verified
    if DatabaseConnection.verify_access() is False:
        logger.warning("Database access is not verified. Running working state.")
        working_state()

    # Ensure the fastf1-cache directory exists
    if not os.path.exists(FASTF1_CACHE_DIR):
        os.makedirs(FASTF1_CACHE_DIR)

    # Enable Fast-F1 cache
    if force_update:
        fastf1.Cache.enable_cache(FASTF1_CACHE_DIR, force_renew=True)
    else:
        fastf1.Cache.enable_cache(FASTF1_CACHE_DIR)
    fastf1.logger.set_log_level(logging.ERROR)

    # Start timing
    start_time = time.time()

    if isinstance(year, list):
        # Handle case when multiple years are provided
        for y in year:
            process_grand_prix_year(y, grand_prix, session_number)
    else:
        # Handle a single year
        process_grand_prix_year(year, grand_prix, session_number)

    # Close database connection
    DatabaseConnection.close_connection()

    # End timing
    end_time = time.time()

    # Calculate duration
    duration = end_time - start_time
    logger.info(f"Data population complete. Duration: {duration:.2f} seconds.")


if __name__ == "__main__":
    import sys
    import threading

    year = int(sys.argv[1])
    grand_prix = int(sys.argv[2])
    session_number = int(sys.argv[3])

    def main_thread():
        main(year, grand_prix, session_number)

    thread = threading.Thread(target=main_thread)
    thread.start()

    thread.join()
