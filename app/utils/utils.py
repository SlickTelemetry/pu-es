import json
import math
import os
import time
import unicodedata
from datetime import timezone
from io import StringIO
from pathlib import Path
from typing import Any, Optional, Union, cast

import fastf1
import pandas as pd
from fastf1.ergast import Ergast
from loguru import logger
from nicegui import ui
from psycopg import sql

from app.models import Driver
from app.utils.constants import (
    FASTF1_CACHE_DIR,
    HASURA_GRAPHQL_ADMIN_SECRET,
    JOLPICA_CUSTOM_CACHE_PATH,
    TELEMETRY_TABLE,
)
from app.utils.db_clients import DatabaseConnection, SupabaseClient

# region general utilities


def convert_to_milliseconds(time_str: str):
    """
    Converts a time string to milliseconds.

    Args:
    - time_str: The time string to be converted.

    Returns:
    - int: The time in milliseconds.
    """

    if pd.isnull(time_str) or time_str is pd.NaT:
        return None
    time_obj = pd.to_timedelta(time_str)
    return int(time_obj.total_seconds() * 1000)


def validate_float(text: dict, key: str):
    """
    Validates a float value in a dictionary.

    Args:
    - text: The dictionary containing the value to be validated.
    - key: The key of the value to be validated.

    Returns:
    - float or None: The validated float value, or None if the value is None or NaN.
    """

    value = text.get(key, None)
    if value is None or (isinstance(value, float) and math.isnan(value)):
        value = None
    return value


def delete_directory(directory_path: str):
    """
    Deletes the specified directory and all its contents.

    Args:
    - directory_path: The path to the directory to be deleted.
    """

    import shutil

    try:
        if os.path.exists(directory_path) and os.path.isdir(directory_path):
            shutil.rmtree(directory_path)
            logger.info(f"Deleted {directory_path}")
        else:
            logger.warning(f"{directory_path} directory already deleted or does not exist.")
    except Exception as e:
        logger.error(f"Failed to delete {directory_path} directory. Reason: {e}")


def sanitize_session_name(val):
    """
    Sanitizes a session name by replacing spaces with underscores and stripping leading/trailing whitespace.

    Args:
    - val: The session name to be sanitized.

    Returns:
    - str: The sanitized session name, or None if the input is NaN or empty.
    """

    return str(val).strip().replace(" ", "_") if pd.notnull(val) and str(val).strip() != "" else None


def sanitize_date(val):
    """
    Converts a pandas Timestamp to an ISO 8601 formatted string with timezone offset.

    UTC times will include +00:00. Naive datetimes will be treated as UTC.

    Args:
    - val: The pandas Timestamp to be converted.

    Returns:
    - str: The ISO 8601 formatted string with offset, or None if input is NaT.
    """

    if pd.isnull(val):
        return None
    try:
        dt = val.to_pydatetime()
        if dt.tzinfo is None:
            # Optionally localize naive datetime to UTC or raise an error
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.isoformat()
    except Exception:
        return None


def remove_accents(input_str: str) -> str:
    """
    Remove accents from a string.

    Args:
    - input_str: The input string from which accents will be removed.

    Returns:
    - str: The input string with accents removed.
    """

    nfkd_form = unicodedata.normalize("NFKD", input_str)
    return "".join([c for c in nfkd_form if not unicodedata.combining(c)])


def throttle():
    """
    Sleep for a short period to throttle the rate of requests.

    This function is used to limit the rate of requests to approximately 3 requests per second,
    which helps to respect a 4 requests per second burst limit for external APIs.
    """

    time.sleep(0.35)  # ~3 rps to respect 4 rps burst


def fetch_with_retries(func, *args, max_retries=5):
    """
    Call a function with retries and exponential backoff.

    This utility attempts to call the provided function with the given arguments.
    If an exception is raised, it will retry up to `max_retries` times, with an
    exponentially increasing delay between attempts (capped at 8 seconds).
    After each attempt (success or failure), a throttle is applied to limit request rate.

    Args:
    - func: The function to call.
    - *args: Arguments to pass to the function.
    - max_retries (int, optional): Maximum number of attempts. Defaults to 5.

    Returns:
    - The result of `func(*args)` if successful, or None if all retries fail.
    """

    delay = 0.5
    for attempt in range(max_retries):
        try:
            return func(*args)
        except Exception:
            if attempt == max_retries - 1:
                return None
            time.sleep(delay)
            delay = min(delay * 2, 8)
        finally:
            throttle()


def safe_int(value):
    """Convert to int, return None if NaN"""

    if pd.isna(value):
        return None
    return int(value)


def safe_float(value):
    """Convert to float, return None if NaN"""

    if pd.isna(value):
        return None
    return float(value)


def safe_str(value):
    """Convert to string, return None if NaN"""

    if pd.isna(value):
        return None
    return str(value)


# endregion general utilities


# region SQL


def _execute_sql_script(script_path: str) -> bool:
    """
    Executes an SQL script from a given file path.

    This function reads an SQL script from the specified file path and executes it
    using a database connection. It ensures that the connection is properly managed
    and closed after execution.

    Args:
    - script_path: The file path to the SQL script to be executed.

    Returns:
    - bool: True if the script was executed successfully, False otherwise.
    """

    conn = DatabaseConnection.get_connection()
    if conn is not None:
        try:
            with open(script_path, "r", encoding="utf-8") as file:
                script_content = file.read()
            with conn.cursor() as cursor:
                cursor.execute(sql.SQL(script_content))
                conn.commit()
            return True
        except Exception as error:
            DatabaseConnection.close_connection()
            logger.error(f"Error: {error}")
            return False

    return False


def db_clean() -> bool:
    """
    Resets the database to a clean state by executing the SQL commands
    from the 'sb_clean.sql' script file.

    Returns:
    - bool: True if the database was cleaned successfully, False otherwise.
    """

    logger.info("Cleaning the database...")
    success = _execute_sql_script("scripts/db_clean.sql")
    if success:
        logger.info("Database cleaned successfully.")
        return True
    else:
        logger.error("Failed to clean the database.")
        return False


def db_prepare() -> bool:
    """
    Resets the database to a clean state, then re-creates the tables
    from 'prepare.sql'.

    Returns:
    - bool: True if the database is prepared, False otherwise.
    """

    logger.info("Preparing the database...")
    success_db_clean = _execute_sql_script("scripts/db_clean.sql")
    success_db_prepare = _execute_sql_script("scripts/db_prepare.sql")

    if success_db_clean and success_db_prepare:
        logger.info("Database is prepared.")
        return True
    else:
        logger.error("Failed to prepare the database.")
        return False


def db_size() -> Optional[str]:
    """
    Return database size as a human-readable string.

    Returns:
    - Optional[str]: Size of db (e.g., '42 MB') or None if an error occurs.
    """

    conn = DatabaseConnection.get_connection()
    if conn is not None:
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT pg_size_pretty(pg_database_size(current_database()));")
                response = cursor.fetchone()
                if response is None or len(response) == 0:
                    logger.error("Failed to retrieve database size.")
                    return None

                if response[0] is None:
                    logger.error("Database size is None.")
                    return None

                size: str = str(response[0])
                logger.info(f"Database size: {size}")
                return size
        except Exception as e:
            logger.error(f"Failed to get database size: {e}")
            return None
    return None


def drop_telemetry_indexes() -> bool:
    """
    Drops the indexes from telemetry, telemetry_sources and telemetry_car_status
    tables to improve performance during bulk insert operations.

    Returns:
    - bool: True if the indexes were dropped successfully, False otherwise.
    """

    logger.info("Dropping telemetry indexes...")
    success = _execute_sql_script("scripts/drop_telemetry_indexes.sql")

    if success:
        logger.info("Telemetry indexes dropped successfully.")
        return True
    else:
        logger.error("Failed to drop telemetry indexes.")
        return False


def create_telemetry_indexes() -> bool:
    """
    Creates the indexes on telemetry, telemetry_sources and telemetry_car_status tables.

    Returns:
    - bool: True if the indexes were created successfully, False otherwise.
    """

    logger.info("Creating telemetry indexes...")

    # Recreate constraints
    success_drop_tel_indexes = _execute_sql_script("scripts/create_telemetry_constraints.sql")

    # Create indexes
    success_create_tel_indexes = _execute_sql_script("scripts/create_telemetry_indexes.sql")

    if success_drop_tel_indexes and success_create_tel_indexes:
        logger.info("Telemetry indexes created successfully.")
        return True
    else:
        logger.error("Failed to create telemetry indexes.")
        return False


def bulk_insert_telemetry_data(telemetry_data_list: list):
    """
    Bulk insert telemetry data into the "telemetry" table using COPY.

    Args:
    - telemetry_data_list: A list of dictionaries containing telemetry data.

    Raises:
    - Exception: If the bulk insert fails.
    """

    buffer = StringIO()

    # Prepare data for copy_from
    for data in telemetry_data_list:
        # Ensure data values are in the correct order matching the table columns
        values = [
            data["id"],
            data["date"],
            data["session_time"],
            data["time"],
            data["source"],
            data["driver_ahead"],
            data["distance_to_driver_ahead"],
            data["distance"],
            data["relative_distance"],
            data["x"],
            data["y"],
            data["z"],
            data["status"],
            data["speed"],
            data["drs"],
            data["rpm"],
            data["gear"],
            data["throttle"],
            data["brake"],
            data["driver_session_id"],
        ]
        # Convert boolean to string representation expected by PostgreSQL
        values = [str(value) if value is not None else "\\N" for value in values]
        buffer.write("\t".join(values) + "\n")
    buffer.seek(0)

    conn = DatabaseConnection.get_connection()
    COPY_SQL = (
        f"COPY {TELEMETRY_TABLE} ("
        "id, date, session_time, time, source, driver_ahead, "
        "distance_to_driver_ahead, distance, relative_distance, x, y, z, "
        "status, speed, drs, rpm, gear, throttle, brake, driver_session_id"
        ") FROM STDIN WITH (FORMAT text, DELIMITER E'\\t', NULL '\\N')"
    )
    if conn is not None:
        try:
            with conn.cursor() as cursor:
                # Specify the columns in the order they appear in the buffer
                with cursor.copy(COPY_SQL) as copy:
                    copy.write(buffer.read())
                conn.commit()
        except Exception as e:
            if conn is not None:
                conn.rollback()
            DatabaseConnection.close_connection()
            logger.error(f"Telemetry bulk insert failed: {e}")
            raise e


def delete_session_data(session_id: str):
    """
    Deletes all data related to a specific session from the database.
    This function deletes entries from several dependent tables and the session itself
    from the 'sessions' table based on the provided session_id. It ensures that all
    related data is removed to maintain database integrity.

    Args:
    - session_id: The ID of the session to be deleted.

    Raises:
    - psycopg2.DatabaseError: If there is an error with the database operation.
    """

    conn = DatabaseConnection.get_connection()
    if conn is not None:
        try:
            with conn.cursor() as cursor:
                # Fetch driver_session_id for the given session_id
                cursor.execute("SELECT id FROM driver_sessions WHERE session_id = %s", (session_id,))
                driver_session_ids = [row[0] for row in cursor.fetchall()]

                # Define the tables and their dependencies
                dependent_tables = [
                    ("track_status", "session_id"),
                    ("race_control_messages", "session_id"),
                    ("weather_data", "session_id"),
                    ("telemetry", "driver_session_id"),
                    ("laps", "driver_session_id"),
                    ("results", "driver_session_id"),
                    ("driver_sessions", "session_id"),
                ]

                # Delete entries in dependent tables
                for table, column in dependent_tables:
                    if column == "driver_session_id":
                        for driver_session_id in driver_session_ids:
                            query = sql.SQL("DELETE FROM {} WHERE {} = %s").format(
                                sql.Identifier(table), sql.Identifier(column)
                            )
                            cursor.execute(query, (driver_session_id,))
                    else:
                        query = sql.SQL("DELETE FROM {} WHERE {} = %s").format(
                            sql.Identifier(table), sql.Identifier(column)
                        )
                        cursor.execute(query, (session_id,))

                # Delete the session itself
                cursor.execute("DELETE FROM sessions WHERE id = %s", (session_id,))

                # Commit the transaction
                conn.commit()

        except Exception as error:
            if conn is not None:
                conn.rollback()
            DatabaseConnection.close_connection()
            logger.error(f"Error: {error}")


def upsert_driver(driver_data: Driver):
    """
    Upsert driver data into the database.
    This function merges the provided driver data into the 'drivers' table.
    If a driver with the same full name and year already exists, it updates the existing record.
    Otherwise, it inserts a new record.

    Args:
    - driver_data: An instance of the Driver class containing driver data.

    Raises:
    - Exception: If there is an error during the upsert operation.
    """

    conn = DatabaseConnection.get_connection()
    MERGE_DRIVER_SQL = """
MERGE INTO drivers d
USING (
    VALUES 
        (%s, %s, %s, %s, %s, %s, 
         %s, %s, %s, %s, %s, %s, %s)
) AS new_data(id, number, broadcast_name, full_name, abbreviation, ergast_id, 
              first_name, last_name, headshot_url, country_code, date_of_birth, nationality, year)
ON d.full_name = new_data.full_name AND d.year = new_data.year
WHEN MATCHED THEN
    UPDATE SET
        number = COALESCE(new_data.number, d.number),
        broadcast_name = COALESCE(new_data.broadcast_name, d.broadcast_name),
        abbreviation = COALESCE(new_data.abbreviation, d.abbreviation),
        ergast_id = COALESCE(new_data.ergast_id, d.ergast_id),
        first_name = COALESCE(new_data.first_name, d.first_name),
        last_name = COALESCE(new_data.last_name, d.last_name),
        headshot_url = COALESCE(new_data.headshot_url, d.headshot_url),
        country_code = COALESCE(new_data.country_code, d.country_code),
        date_of_birth = COALESCE(new_data.date_of_birth, d.date_of_birth),
        nationality = COALESCE(new_data.nationality, d.nationality)
WHEN NOT MATCHED THEN
    INSERT (id, number, broadcast_name, full_name, abbreviation, ergast_id, 
            first_name, last_name, headshot_url, country_code, date_of_birth, nationality, year)
    VALUES (new_data.id, new_data.number, new_data.broadcast_name, new_data.full_name, 
            new_data.abbreviation, new_data.ergast_id, new_data.first_name, new_data.last_name, 
            new_data.headshot_url, new_data.country_code, new_data.date_of_birth, new_data.nationality, new_data.year);
"""
    if conn is not None:
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    MERGE_DRIVER_SQL,
                    driver_data.to_merge_values(),
                )
                conn.commit()
        except Exception as error:
            logger.error(f"Error: {error}")
            if conn is not None:
                conn.rollback()


# endregion SQL


# region supabase


def find_in_table(table_name: str, **kwargs):
    """
    Find rows in a table based on specific column values.

    Args:
    - table_name: The name of the table to search in.
    - kwargs: Column-value pairs to search for in the specified table.

    Returns:
    - List: A list of rows matching the search criteria.

    Raises:
    - Exception: If an error occurs during the search process.
    """

    supabase = SupabaseClient.get_client()
    if supabase is not None:
        try:
            query = supabase.table(table_name).select("*").limit(1)
            for column_name, value in kwargs.items():
                query = query.eq(column_name, value)
            response = query.execute()

            logger.debug(f"Found {response.count} rows in {table_name}: {response.data}")

            return response.data
        except Exception as e:
            raise e


def insert_into_table(table_name: str, data: Union[dict, list[dict]]):
    """
    Insert data into the specified table.

    Args:
    - table_name: The name of the table to insert data into.
    - data: The data to be inserted into the table.

    Raises:
    - Exception: If an error occurs while inserting data into the table.
    """

    supabase = SupabaseClient.get_client()
    if supabase is not None:
        try:
            response = supabase.table(table_name).insert(data).execute()

            logger.debug(f"Inserted {response.count} rows into {table_name}: {response.data}")
        except Exception as e:
            raise e


def upsert_into_table(
    table_name: str,
    data: Union[dict, list[dict]],
    on_conflict: str = "",
    ignore_duplicates: bool = False,
):
    """
    Upsert data into the specified table.

    Args:
    - table_name: The name of the table to upsert data into.
    - data: The data to be upserted into the table.
    - on_conflict: Comma separated columns to use for conflict resolution
    - ignore_duplicates: If True, ignore duplicates when upserting data.

    Raises:
    - Exception: If an error occurs while upserting data into the table.
    """

    supabase = SupabaseClient.get_client()
    if supabase is not None:
        try:
            if on_conflict == "":
                response = supabase.table(table_name).upsert(data).execute()
            else:
                response = (
                    supabase.table(table_name)
                    .upsert(
                        data,
                        on_conflict=on_conflict,
                        ignore_duplicates=ignore_duplicates,
                    )
                    .execute()
                )

            logger.debug(f"Upserted {response.count} rows into {table_name}: {response.data}")
        except Exception as e:
            raise e


def update_table(table_name: str, data: dict, **kwargs):
    """
    Update rows in the specified table based on a condition.

    Args:
    - table_name: The name of the table to update.
    - data: The data to update in the table.
    - condition: The condition to filter rows to be updated.

    Raises:
    - Exception: If an error occurs while updating the table.
    """

    supabase = SupabaseClient.get_client()
    if supabase is not None:
        try:
            query = supabase.table(table_name).update(data)
            for column_name, value in kwargs.items():
                query = query.eq(column_name, value)
            response = query.execute()

            logger.debug(f"Found {response.count} rows in {table_name}: {response.data}")
        except Exception as e:
            raise e


# endregion supabase


# region fastf1


def check_round_validity(year: int, round: int) -> bool:
    """
    Check the validity of a round for a given year.

    Args:
    - year: The year of the Formula 1 season.
    - round: The round number to check.

    Returns:
    - bool: True if the round is valid, False otherwise.
    """

    event_schedule = fastf1.get_event_schedule(year, include_testing=False)
    return 1 <= round <= len(event_schedule)


def check_round_exists(year: int, grand_prix: int) -> bool:
    """
    Check if a round exists for a given year and grand prix.

    Args:
    - year: The year of the round.
    - grand_prix: The name of the grand prix.

    Returns:
    - bool: True if the round exists, False otherwise.
    """

    if check_round_validity(year, grand_prix):
        event = fastf1.get_event(year, grand_prix)
        return True if event is not None else False
    else:
        logger.warning(f"Invalid round number: {grand_prix} in the year {year}.")
        return False


def delete_fastf1_cache() -> bool:
    """
    Deletes the Fast-F1 cache directory.

    This function checks if the Fast-F1 cache directory exists and deletes it.

    Returns:
    - bool: True if the cache was successfully deleted, False otherwise.
    """

    if os.path.exists(FASTF1_CACHE_DIR):
        # fastf1.Cache.clear_cache(FASTF1_CACHE_DIR, deep=True)
        delete_directory(FASTF1_CACHE_DIR)
        return True
    else:
        logger.warning("Fast-F1 cache directory does not exist.")
        return False


def custom_jolpica_cache(years: list[int] = [], rounds: Optional[list[int]] = None):
    """
    Generate custom Jolpica cache for the given years and optionally specific rounds.

    Args:
        years: List of years to process
        rounds: Optional list of rounds to process. Only used when exactly one year is provided.
                If 2+ years are provided, rounds are ignored.
    """
    # FastF1 options
    fastf1.Cache.enable_cache(FASTF1_CACHE_DIR)
    ergast = Ergast(result_type="raw", auto_cast=True)

    base_path = Path(JOLPICA_CUSTOM_CACHE_PATH)
    file_name_prefix = "data"

    # Validate input parameters
    if len(years) == 0:
        logger.error("No years provided")
        return

    if len(years) > 1 and rounds is not None:
        logger.warning("Multiple years provided, ignoring rounds parameter")
        rounds = None

    for year in years:
        logger.info(f"Processing year {year}...")

        # Year-specific file path
        year_out_path = base_path / f"{file_name_prefix}_{year}.json"

        # Load only this year's existing data
        if year_out_path.exists():
            try:
                with year_out_path.open("r", encoding="utf-8") as f:
                    year_data = json.load(f)
            except Exception:
                year_data = {}
        else:
            year_data = {}

        # Ensure year_data is a dict
        if not isinstance(year_data, dict):
            year_data = {}

        # Get schedule for this year
        schedule = fastf1.get_event_schedule(year=year, include_testing=False)

        # Filter rounds if specific rounds are requested
        rounds_to_process = []
        if rounds is not None and len(years) == 1:
            # Validate rounds for the specific year
            valid_rounds = []
            for round_num in rounds:
                if check_round_validity(year, round_num):
                    valid_rounds.append(round_num)
                else:
                    logger.warning(f"Invalid round {round_num} for year {year}, skipping")
            rounds_to_process = valid_rounds
        else:
            # Process all rounds for the year
            rounds_to_process = [int(row["RoundNumber"]) for _, row in schedule.iterrows()]

        for _, row in schedule.iterrows():
            round = int(row["RoundNumber"])

            # Skip this round if we're filtering by specific rounds
            if rounds is not None and len(years) == 1 and round not in rounds_to_process:
                continue

            round_key = str(round)

            # Fetch circuit, constructor standings and driver standings for this round
            circuit_data = fetch_with_retries(ergast.get_circuits, year, round)
            constructor_data = fetch_with_retries(ergast.get_constructor_standings, year, round)
            driver_data = fetch_with_retries(ergast.get_driver_standings, year, round)

            round_data = {}

            # Add circuit data (raw JSON format)
            if circuit_data and len(circuit_data) > 0:
                circuit = circuit_data[0]
                round_data["circuit"] = {
                    "circuitId": circuit["circuitId"],
                    "url": circuit["url"],
                    "circuitName": circuit["circuitName"],
                    "location": {
                        "lat": safe_float(circuit["Location"]["lat"]),
                        "long": safe_float(circuit["Location"]["long"]),
                        "locality": circuit["Location"]["locality"],
                        "country": circuit["Location"]["country"],
                    },
                }

            # Add constructor standings (raw JSON format)
            if constructor_data and len(constructor_data) > 0:
                try:
                    constructor_standings_data = constructor_data[0]["ConstructorStandings"]
                    constructor_standings = []
                    for cs in constructor_standings_data:
                        constructor_standings.append(
                            {
                                "position": safe_int(cs.get("position")),
                                "positionText": cs.get("positionText"),
                                "points": safe_float(cs.get("points")),
                                "wins": safe_int(cs.get("wins")),
                                "constructorId": cs.get("Constructor", {}).get("constructorId"),
                                "constructorUrl": cs.get("Constructor", {}).get("url"),
                                "constructorName": cs.get("Constructor", {}).get("name"),
                                "constructorNationality": cs.get("Constructor", {}).get("nationality"),
                            }
                        )
                    round_data["constructorStandings"] = constructor_standings  # type: ignore[assignment]
                except Exception as e:
                    logger.error(f"Error processing constructor standings for {year} round {round}: {e}")
                    logger.error("Constructor data:", constructor_data)

            # Add driver standings (raw JSON format)
            if driver_data and len(driver_data) > 0:
                try:
                    driver_standings_data = driver_data[0]["DriverStandings"]
                    driver_standings = []
                    for ds in driver_standings_data:
                        driver = ds.get("Driver", {})
                        constructors = ds.get("Constructors", [])

                        constructor_list = []
                        for c in constructors:
                            constructor_list.append(
                                {
                                    "constructorId": c.get("constructorId"),
                                    "url": c.get("url"),
                                    "name": c.get("name"),
                                    "nationality": c.get("nationality"),
                                }
                            )

                        driver_standings.append(
                            {
                                "position": safe_int(ds.get("position")),
                                "positionText": ds.get("positionText"),
                                "points": safe_float(ds.get("points")),
                                "wins": safe_int(ds.get("wins")),
                                "driverId": driver.get("driverId"),
                                "driverNumber": safe_int(driver.get("permanentNumber")),
                                "driverCode": driver.get("code"),
                                "driverUrl": driver.get("url"),
                                "givenName": driver.get("givenName"),
                                "familyName": driver.get("familyName"),
                                "dateOfBirth": safe_str(driver.get("dateOfBirth")),
                                "driverNationality": driver.get("nationality"),
                                "constructors": constructor_list,
                            }
                        )
                    round_data["driverStandings"] = driver_standings  # type: ignore[assignment]
                except Exception as e:
                    logger.error(f"Error processing driver standings for {year} round {round}: {e}")
                    logger.error("Driver data:", driver_data)

            # Merge with existing data or create new round
            if round_key in year_data:
                year_data[round_key].update(round_data)
            else:
                year_data[round_key] = round_data

        # Write year-specific file
        with year_out_path.open("w", encoding="utf-8") as f:
            json.dump(year_data, f, ensure_ascii=False, indent=2)

        logger.info(f"Completed year {year} - saved to {year_out_path}")

    logger.info("All years processed!")


def read_jolpica_cache(year: int, round_number: Optional[int] = None) -> dict[str, Any]:
    """
    Read data from Jolpica cache JSON files.

    Args:
    - year: The year to read data for
    - round_number: Optional round number to read specific round data.
                    If None, returns all rounds for the year.

    Returns:
    -  dict: The cached data for the specified year/round, or empty dict if not found.
    """

    base_path = Path(JOLPICA_CUSTOM_CACHE_PATH)
    file_name_prefix = "data"
    year_file_path = base_path / f"{file_name_prefix}_{year}.json"

    if not year_file_path.exists():
        logger.warning(f"No Jolpica cache file found for year {year}")
        return {}

    try:
        with year_file_path.open("r", encoding="utf-8") as f:
            year_data = json.load(f)

        if round_number is not None:
            round_key = str(round_number)
            if round_key in year_data:
                return cast(dict[str, Any], year_data[round_key])
            else:
                logger.warning(f"No data found for year {year}, round {round_number}")
                return {}

        return cast(dict[str, Any], year_data)

    except Exception as e:
        logger.error(f"Error reading Jolpica cache for year {year}: {e}")
        return {}


def get_jolpica_circuit_data(year: int, round_number: int) -> dict[str, Any]:
    """
    Get circuit data from Jolpica cache for a specific year and round.

    Args:
    - year: The year to get circuit data for
    - round_number: The round number to get circuit data for

    Returns:
    - dict: Circuit data or empty dict if not found
    """

    round_data = read_jolpica_cache(year, round_number)
    circuit = round_data.get("circuit", {})
    return cast(dict[str, Any], circuit)


def get_jolpica_driver_standings(year: int, round_number: int) -> list[dict[str, Any]]:
    """
    Get driver standings from Jolpica cache for a specific year and round.

    Args:
    - year: The year to get driver standings for
    - round_number: The round number to get driver standings for

    Returns:
    - list: List of driver standings or empty list if not found
    """

    round_data = read_jolpica_cache(year, round_number)
    standings = round_data.get("driverStandings", [])
    return cast(list[dict[str, Any]], standings)


def get_jolpica_constructor_standings(year: int, round_number: int) -> list[dict[str, Any]]:
    """
    Get constructor standings from Jolpica cache for a specific year and round.

    Args:
    - year: The year to get constructor standings for
    - round_number: The round number to get constructor standings for

    Returns:
    - list: List of constructor standings or empty list if not found
    """

    round_data = read_jolpica_cache(year, round_number)
    standings = round_data.get("constructorStandings", [])
    return cast(list[dict[str, Any]], standings)


# endregion fastf1


# region hasura


def setup_hasura() -> bool:
    """
    Sets up Hasura by replacing its metadata with the contents of a JSON file.

    This function reads metadata from a JSON file located at "docker/hasura_metadata.json",
    constructs a payload to replace the existing metadata in Hasura, and sends a POST request
    to the Hasura metadata API endpoint.

    The metadata file is essentially a snapshot of the Hasura metadata after
    1. tracking tables and relationships
    2. setting relevant tables and enum tables

    Restoring the metadata ensures that the Hasura instance is in a consistent state
    and ready for GraphQL queries.

    Raises:
    - Exception: If there is an error during the request to the Hasura API.

    Returns:
    - bool: True if the Hasura setup was successful, False
    """

    import json

    import requests

    url = os.environ.get("HASURA_METADATA_URL", "http://localhost:54323/v1/metadata")
    headers = {
        "Content-Type": "application/json",
        "X-Hasura-Role": "admin",
        "x-hasura-admin-secret": HASURA_GRAPHQL_ADMIN_SECRET,
    }

    with open("app/assets/hasura_metadata.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    metadata_object = data.get("metadata", {})
    payload = {
        "type": "replace_metadata",
        "version": 2,
        "args": {
            "allow_inconsistent_metadata": False,
            "allow_warnings": False,
            "metadata": metadata_object,
        },
    }

    try:
        response = requests.post(url, json=payload, headers=headers)
        if response.status_code == 200:
            logger.info("Hasura setup successful.")
            return True
        else:
            logger.error(f"Failed to setup hasura. {response.status_code} - {response.text}")
            return False
    except Exception as e:
        logger.error(f"Failed to setup hasura. Error: {e}")
        return False


def export_hasura_metadata() -> bool:
    """
    Exports Hasura metadata to a JSON file.

    This function sends a request to the Hasura metadata API to export the current metadata.
    The metadata is then saved to a file named 'docker/hasura_metadata.json'.

    Raises:
    - Exception: If there is an error during the request or file writing process.

    Returns:
    - bool: True if the Hasura metadata export was successful, False
    """

    import json

    import requests

    url = os.environ.get("HASURA_METADATA_URL", "http://localhost:54323/v1/metadata")
    headers = {
        "Content-Type": "application/json",
        "X-Hasura-Role": "admin",
        "x-hasura-admin-secret": HASURA_GRAPHQL_ADMIN_SECRET,
    }
    payload = {"type": "export_metadata", "version": 2, "args": {}}

    try:
        response = requests.post(url, json=payload, headers=headers)
        if response.status_code == 200:
            with open("app/assets/hasura_metadata.json", "w", encoding="utf-8") as f:
                json.dump(response.json(), f, indent=2)
            logger.info("Hasura metadata exported successfully.")
            return True
        else:
            logger.error(f"Failed to export Hasura metadata. {response.status_code} - {response.text}")
            return False
    except Exception as e:
        logger.error(f"Failed to export Hasura metadata. Error: {e}")
        return False


# endregion hasura


# region nicegui


async def show_confirmation_dialog(
    message: str = "Are you sure?", yes_text: str = "Yes", no_text: str = "No", yes_color: str = "red"
) -> bool:
    """Show a customizable confirmation dialog."""

    with ui.dialog() as dialog, ui.card():
        ui.label(message)
        with ui.row():
            ui.button(yes_text, on_click=lambda: dialog.submit(True)).props(f"color={yes_color}")
            ui.button(no_text, on_click=lambda: dialog.submit(False))

    result = await dialog
    return bool(result)


# endregion nicegui
