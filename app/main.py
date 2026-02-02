import logging
import os
import time
from typing import Optional, Union

import fastf1
import fastf1.core
import fastf1.logger
from loguru import logger

from app.utils.constants import CACHE_ONLY_SESSION_LOAD_DELAY, FASTF1_CACHE_DIR, SESSIONS_TABLE
from app.utils.db_clients import DatabaseConnection
from app.utils.ingest_helpers import (
    insert_circuit_data,
    insert_constructors,
    insert_drivers_and_sessions,
    insert_event_data,
    insert_event_schedule,
    insert_laps_data,
    insert_race_control_messages,
    insert_results,
    insert_session_data,
    insert_standings,
    insert_telemetry_data_binning,
    insert_telemetry_data_binning_copy,
    insert_telemetry_data_binning_streaming,
    insert_telemetry_data_per_lap,
    insert_telemetry_data_per_lap_copy,
    insert_telemetry_data_per_lap_streaming,
    insert_track_status,
    insert_weather_data,
    load_session_data,
    update_driver_sessions_with_constructor,
)
from app.utils.utils import (
    create_telemetry_indexes as utils_create_telemetry_indexes,
    db_prepare,
    delete_session_data,
    drop_telemetry_indexes as utils_drop_telemetry_indexes,
    find_in_table,
    sanitize_date,
    validate_jolpica_cache_for_weekend,
)


def main(
    year: Union[int, list[int]],
    grand_prix: Optional[Union[int, list[int]]] = None,
    session_number: Optional[Union[int, list[int]]] = None,
    cache_only: bool = False,
    no_cache: bool = False,
    force_update_database: bool = False,
    force_update_fastf1_cache: bool = False,
    drop_telemetry_indexes: bool = False,
    use_telemetry_binning: bool = False,
    skip_telemetry_ingestion: bool = False,
    use_optimized_telemetry: bool = False,
    use_streaming_telemetry: bool = False,
) -> bool:
    """
    Populates data for a specific session, weekend, or season based on the provided arguments.

    Args:
    - year: The year or list of years for the data to be populated.
    - grand_prix: The number or list of Grand Prix. If not provided, data will be populated for all Grands Prix in the \
        given year(s).
    - session_number: The number or list of session numbers. If not provided, data will be populated for all sessions \
        in the given Grand Prix.
    - cache_only: If True, only the Fast-F1 cache will be populated. Cannot be used with no_cache.
    - no_cache: If True, the Fast-F1 cache will not be populated. Cannot be used with cache_only.
    - force_update_database: If True, existing database entries will be deleted and re-populated.
    - force_update_fastf1_cache: If True, existing Fast-F1 cache will be renewed.
    - drop_telemetry_indexes: If True, telemetry indexes will be dropped before data population and re-created after.
    - use_telemetry_binning: If True, telemetry data will be binned before ingestion.
    - skip_telemetry_ingestion: If True, telemetry data will not be ingested into the database.
    - use_optimized_telemetry: If True, telemetry data will be ingested using the optimized method.
    - use_streaming_telemetry: If True, telemetry data will be ingested using the streaming method.
    
    Returns:
    - bool: True if the operation is successful, False otherwise.
    """

    def process_grand_prix_year(
        year: int, grand_prix: Optional[Union[int, list[int]]], session_number: Optional[Union[int, list[int]]]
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
                logger.info(f"Processing Grands Prix {grand_prix} for {year}...")
                for gp in grand_prix:
                    logger.info(f"Processing Grand Prix {gp}...")
                    process_sessions_for_grand_prix(year, gp, session_number)
                    logger.info(f"Grand Prix {gp} processing complete.")
                logger.info(f"Grands Prix {grand_prix} for {year} processed.")
            else:
                logger.info(f"Processing Grand Prix {grand_prix} for {year}...")
                process_sessions_for_grand_prix(year, grand_prix, session_number)
                logger.info(f"Grand Prix {grand_prix} for {year} processed.")
        else:
            # Process all grand prix for the year
            if not cache_only:
                insert_event_schedule(years=[year], all=False)
            logger.info(f"Processing all Grands Prix for {year}...")

            event_schedule = fastf1.get_event_schedule(year, include_testing=False)
            for gp in range(1, len(event_schedule) + 1):
                logger.info(f"Processing Grand Prix {gp}...")
                process_sessions_for_grand_prix(year, gp, session_number)
                logger.info(f"Grand Prix {gp} processing complete.")
            logger.info(f"All Grands Prix for {year} processed.")

    def process_sessions_for_grand_prix(year: int, grand_prix: int, session_number: Optional[Union[int, list[int]]]):
        """
        Processes sessions for a specific grand prix and session number or all sessions.

        Args:
        - year: The year of the data.
        - grand_prix: The number of the Grand Prix.
        - session_number: Session number or list of session numbers.
        """

        # Validate jolpica cache for this weekend if:
        # - Processing whole weekend (session_number is None)
        # - OR processing specific session(s) that includes session 5
        should_validate = False
        if session_number is None:
            should_validate = True
        elif isinstance(session_number, int):
            should_validate = session_number == 5
        elif isinstance(session_number, list):
            should_validate = 5 in session_number

        if should_validate:
            is_valid, error_message = validate_jolpica_cache_for_weekend(year, grand_prix)
            if not is_valid:
                logger.error(f"Jolpica cache validation failed: {error_message}")
                logger.error(
                    "Please update the jolpica cache first using the custom-jolpica-cache-* command, \
then retry the ingestion."
                )
                return

        if session_number:
            # Process specific session(s)
            if isinstance(session_number, list):
                logger.info(f"Processing sessions {session_number} for Grand Prix {grand_prix}...")
                for session_num in session_number:
                    logger.info(f"Processing session {session_num}...")
                    session = load_session_data(year, grand_prix, session_num)

                    if cache_only:
                        time.sleep(CACHE_ONLY_SESSION_LOAD_DELAY)
                        continue

                    if session:
                        process_session(session, year, grand_prix, session_num)
                        logger.info(f"Session {session_num} processing complete.")
                logger.info(f"Sessions {session_number} for Grand Prix {grand_prix} processed.")
            else:
                # Process a single session
                logger.info(f"Processing session {session_number}...")
                session = load_session_data(year, grand_prix, session_number)

                if session and not cache_only:
                    process_session(session, year, grand_prix, session_number)
                    logger.info(f"Session {session_number} processing complete.")
        else:
            # Process all sessions (1 to 5) for the grand prix
            logger.info(f"Processing all sessions for Grand Prix {grand_prix}...")
            for session_num in range(1, 6):
                logger.info(f"Processing session {session_num}...")
                session = load_session_data(year, grand_prix, session_num)

                if cache_only:
                    time.sleep(CACHE_ONLY_SESSION_LOAD_DELAY)
                    continue

                if session:
                    process_session(session, year, grand_prix, session_num)
                    logger.info(f"Session {session_num} - {session.name} processing complete.")

            logger.info(f"All sessions for Grand Prix {grand_prix} processed.")

    def process_session(session: fastf1.core.Session, year: int, grand_prix: int, session_number: int):
        """
        Processes the given session data and inserts it into the respective database tables.

        Args:
        - session: The session data to be processed.
        - year: The year of the session.
        - grand_prix: The number of the Grand Prix.
        - session_number: The number of the session.
        """

        if session is not None:
            try:
                # Check if the session is already in the database
                existing_session = find_in_table(SESSIONS_TABLE, date=sanitize_date(session.date))
                if existing_session and len(existing_session) > 0:
                    if force_update_database:
                        # Retrieve session_id from the database
                        session_id = existing_session[0]["id"]
                        # Delete existing session data
                        logger.warning(f"Force update enabled. Deleting existing data for session {session_id}.")
                        delete_session_data(session_id)
                        logger.warning(f"Existing data for session {session_id} deleted.")
                    else:
                        logger.error(f"Session {session.name} already exists in the database. Skipping ingestion.")
                        return

                # Insert data into 'events' table
                event_id = insert_event_data(session)

                # Insert data into 'circuits' table
                circuit_id = insert_circuit_data(session, year, grand_prix)

                # Insert data into 'sessions' table
                session_id = insert_session_data(session, event_id, circuit_id, session_number)

                # Insert drivers and driver_sessions
                driver_map, driver_session_map = insert_drivers_and_sessions(session, session_id)

                # Insert constructors and update driver_sessions
                constructor_map = insert_constructors(session, year, grand_prix, session_number)
                update_driver_sessions_with_constructor(session, session_id, driver_map, constructor_map, event_id)

                # Insert results data
                insert_results(session, driver_session_map)

                if session.name == "Race":
                    # Insert standings
                    insert_standings(year, grand_prix)

                # Insert laps data and build an in-memory mapping so telemetry rows
                # can be linked directly to their corresponding laps.
                lap_id_map = insert_laps_data(session, driver_session_map)

                # Insert weather data
                insert_weather_data(session, session_id)

                # Insert telemetry data
                if not skip_telemetry_ingestion:
                    # When either optimized or streaming telemetry is requested,
                    # prefer COPY-based ingestion paths (implemented in helpers)
                    # while still respecting the primary strategy switch between
                    # lap-by-lap and binning.
                    if use_telemetry_binning:
                        if use_streaming_telemetry:
                            insert_telemetry_data_binning_streaming(session, driver_session_map, lap_id_map)
                        elif use_optimized_telemetry:
                            insert_telemetry_data_binning_copy(session, driver_session_map, lap_id_map)
                        else:
                            insert_telemetry_data_binning(session, driver_session_map, lap_id_map)
                    else:
                        if use_streaming_telemetry:
                            insert_telemetry_data_per_lap_streaming(session, driver_session_map, lap_id_map)
                        elif use_optimized_telemetry:
                            insert_telemetry_data_per_lap_copy(session, driver_session_map, lap_id_map)
                        else:
                            insert_telemetry_data_per_lap(session, driver_session_map, lap_id_map)

                # Insert track status data
                insert_track_status(session, session_id)

                # Insert race control messages
                insert_race_control_messages(session, session_id)
            except Exception as e:
                logger.error(f"Error processing session {session.name}: {e}")
                return

    # Log all arguments
    logger.info(
        f"Arguments received:\n"
        f"  year: {year}\n"
        f"  grand_prix: {grand_prix}\n"
        f"  session_number: {session_number}\n"
        f"  cache_only: {cache_only}\n"
        f"  no_cache: {no_cache}\n"
        f"  force_update_database: {force_update_database}\n"
        f"  force_update_fastf1_cache: {force_update_fastf1_cache}\n"
        f"  drop_telemetry_indexes: {drop_telemetry_indexes}\n"
        f"  use_telemetry_binning: {use_telemetry_binning}\n"
        f"  skip_telemetry_ingestion: {skip_telemetry_ingestion}\n"
        f"  use_optimized_telemetry: {use_optimized_telemetry}\n"
        f"  use_streaming_telemetry: {use_streaming_telemetry}"
    )

    total_time_start = time.time()

    # Check if database is connected
    if not cache_only and DatabaseConnection.get_connection() is None:
        logger.error("Database connection is not established. Exiting.")
        return False

    # Check if database access is verified
    if not cache_only and DatabaseConnection.verify_access() is False:
        logger.warning("Database access is not verified. Running db-prepare script.")
        db_prepare()

    # If no_cache is True, do not populate Fast-F1 cache
    if no_cache:
        fastf1.Cache.set_disabled()
    else:
        # Ensure the fastf1-cache directory exists
        if not os.path.exists(FASTF1_CACHE_DIR):
            os.makedirs(FASTF1_CACHE_DIR)

        # Enable Fast-F1 cache
        fastf1.Cache.enable_cache(FASTF1_CACHE_DIR, force_renew=force_update_fastf1_cache)

    fastf1.logger.set_log_level(logging.ERROR)

    # Drop telemetry indexes for performance
    if drop_telemetry_indexes:
        utils_drop_telemetry_indexes()

    # Start data population timing
    data_population_start_time = time.time()
    logger.info(f"Starting {'cache' if cache_only else 'data'} population...")

    if isinstance(year, list):
        # Handle case when a list of years is provided
        logger.info(f"Processing years {year}...")
        for y in year:
            logger.info(f"Processing year {y}...")
            process_grand_prix_year(y, grand_prix, session_number)
            logger.info(f"Year {y} processing complete.")
        logger.info(f"Years {year} processed.")
    else:
        # Handle a single year
        logger.info(f"Processing year {year}...")
        process_grand_prix_year(year, grand_prix, session_number)
        logger.info(f"Year {year} processing complete.")

    # Close database connection
    if not cache_only:
        DatabaseConnection.close_connection()

    # End database population timing
    data_population_end_time = time.time()
    data_population_duration = data_population_end_time - data_population_start_time
    logger.info(
        f"{'Cache' if cache_only else 'Data'} population complete. Duration: {data_population_duration:.2f} seconds."
    )

    # Create telemetry indexes
    if drop_telemetry_indexes:
        # Start telemetry indexing timing
        telemetry_indexing_start_time = time.time()

        success = utils_create_telemetry_indexes()
        if success:
            # End telemetry indexing timing
            telemetry_indexing_end_time = time.time()
            telemetry_indexing_duration = telemetry_indexing_end_time - telemetry_indexing_start_time
            logger.info(f"Telemetry table indexing complete. Duration: {telemetry_indexing_duration:.2f} seconds.")
        else:
            logger.error("Error creating telemetry indexes.")

    total_time_end = time.time()
    total_time = total_time_end - total_time_start
    logger.info(f"Total time: {total_time:.2f} seconds.")

    return True
