import math
import os
import unicodedata
from datetime import timezone
from io import StringIO
from typing import Union

import fastf1
import pandas as pd
from loguru import logger
from nicegui import ui
from psycopg import sql

from app.models import Driver
from app.utils.constants import FASTF1_CACHE_DIR, HASURA_GRAPHQL_ADMIN_SECRET, TELEMETRY_TABLE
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


def db_size() -> str | None:
    """
    Return database size as a human-readable string.

    Returns:
    - str: Size of db (e.g., '42 MB') | None if an error occurs.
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
