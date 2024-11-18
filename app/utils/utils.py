import logging
import math
from io import StringIO
from typing import List, Union

import fastf1
import pandas as pd
import psycopg2
import typer
from psycopg2 import sql

from app.utils.constants import DB_VOLUME_DIR, EVENTS_TABLE, TELEMETRY_TABLE
from app.utils.db_clients import DatabaseConnection, SupabaseClient
from logger import logger


def convert_to_milliseconds(time_str: str):
    """
    Converts a time string to milliseconds.

    Args:
    - time_str: The time string to be converted.

    Returns:
    - int: The time in milliseconds.
    """

    if pd.isnull(time_str):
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


def verify_database_access():
    """
    Verifies if the database is accessible by performing a simple query.

    Raises:
    - Exception: If the database is not accessible, an exception is logged.
    """

    supabase = supabase = SupabaseClient.get_client()
    try:
        # Perform a simple query to check if the database is accessible
        supabase.table(EVENTS_TABLE).select("*").limit(1).execute()
    except Exception as e:
        logging.error(f"Database is not accessible: {e}")


def clean_slate():
    """
    Resets the database to a clean state by executing the SQL commands
    from the 'clean_slate.sql' script file.

    Raises:
    - psycopg2.DatabaseError: If there is an error with the database
    connection or execution of the SQL commands.
    """

    conn = None
    try:
        conn = DatabaseConnection.get_connection()

        cursor = conn.cursor()

        with open("scripts/clean_slate.sql", "r") as file:
            clean_slate_sql = file.read()

        cursor.execute(sql.SQL(clean_slate_sql))
        conn.commit()
    except (Exception, psycopg2.DatabaseError) as error:
        print(f"Error: {error}")
    finally:
        if cursor:
            cursor.close()
        DatabaseConnection.close_connection()


def working_state():
    """
    Resets the database to a clean state by executing the SQL commands
    from the 'clean_slate.sql' script file. Then it re-creates the tables
    and enums from the 'PUES.sql' script file.

    Raises:
    - psycopg2.DatabaseError: If there is an issue with the database connection or execution of SQL scripts.
    """

    conn = None
    try:
        conn = DatabaseConnection.get_connection()

        cursor = conn.cursor()

        # Run clean_slate.sql
        with open("scripts/clean_slate.sql", "r", encoding="utf-8") as file:
            clean_slate_sql = file.read()
        cursor.execute(sql.SQL(clean_slate_sql))
        conn.commit()

        # Run PUES.sql
        with open("scripts/PUES.sql", "r", encoding="utf-8") as file:
            pues_sql = file.read()
        cursor.execute(sql.SQL(pues_sql))
        conn.commit()

    except (Exception, psycopg2.DatabaseError) as error:
        print(f"Error: {error}")
    finally:
        if cursor:
            cursor.close()
        DatabaseConnection.close_connection()


def check_round_validity(year: int, round: int):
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


def check_round_exists(year: int, grand_prix: int):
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
        if event is not None:
            return True
    else:
        logger.error(f"Invalid round number: {grand_prix} in the year {year}.")
        return False


def find_in_table(table_name: str, column_name: str, value: str):
    """
    Find rows in a table based on a specific column value.

    Args:
    - table_name: The name of the table to search in.
    - column_name: The name of the column to search in.
    - value: The value to search for in the specified column.

    Returns:
    - List: A list of rows matching the search criteria.

    Raises:
    - Exception: If an error occurs during the search process.
    """

    supabase = SupabaseClient.get_client()

    try:
        response = supabase.table(table_name).select("*").eq(column_name, value).execute()
        if hasattr(response, "error") and response.error:
            logger.error(f"Error finding in {table_name}: {response.error}")
        else:
            logger.debug(f"Found {response.count} rows in {table_name}: {response.data}")
            return response.data
    except Exception as e:
        logger.error(f"Exception when finding in {table_name}: {e}")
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

    try:
        response = supabase.table(table_name).insert(data).execute()
        if hasattr(response, "error") and response.error:
            logger.error(f"Error inserting into {table_name}: {response.error}")
        else:
            logger.debug(f"Inserted {response.count} rows into {table_name}: {response.data}")
    except Exception as e:
        logger.error(f"Exception when inserting into {table_name}: {e}")
        raise e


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
            data["source"].value,  # enum
            data["driver_ahead"],
            data["distance_to_driver_ahead"],
            data["distance"],
            data["relative_distance"],
            data["x"],
            data["y"],
            data["z"],
            data["status"].value,  # enum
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
    cursor = conn.cursor()
    try:
        # Specify the columns in the order they appear in the buffer
        cursor.copy_from(
            buffer,
            TELEMETRY_TABLE,
            sep="\t",
            null="\\N",
            columns=(
                "id",
                "date",
                "session_time",
                "time",
                "source",
                "driver_ahead",
                "distance_to_driver_ahead",
                "distance",
                "relative_distance",
                "x",
                "y",
                "z",
                "status",
                "speed",
                "drs",
                "rpm",
                "gear",
                "throttle",
                "brake",
                "driver_session_id",
            ),
        )
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error(f"Bulk insert failed: {e}")
        raise e
    finally:
        cursor.close()


def validate_unique_list_items(values: List[int]) -> List[int]:
    """
    Validates that all items in the provided list are unique.

    Args:
    - values: A list of integers to be validated.

    Returns:
    - values: The original list if all items are unique.

    Raises:
    - typer.BadParameter: If the list contains duplicate items.
    """

    if len(values) != len(set(values)):
        raise typer.BadParameter("Numbers must be unique.")
    return values


def delete_directory(directory_path: str):
    import os
    import shutil

    import docker
    from docker.errors import NotFound

    # Check if the directory is the database volume directory
    # If it is, check if the database container is running
    if directory_path == DB_VOLUME_DIR:
        client = docker.from_env()  # type: ignore[attr-defined]
        container_name = "supabase-db"

        try:
            container = client.containers.get(container_name)
            if container.status == "running":
                typer.echo(f"Container '{container_name}' is running. Skipping deletion.")
                return
        except NotFound:
            typer.echo(f"Container '{container_name}' not found. Proceeding with deletion.")

    # Delete the directory
    try:
        if os.path.exists(directory_path) and os.path.isdir(directory_path):
            shutil.rmtree(directory_path)
            typer.echo(f"Deleted {directory_path}")
        else:
            typer.echo(f"{directory_path} does not exist")
    except Exception as e:
        typer.echo(f"Failed to delete {directory_path}. Reason: {e}")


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

    try:
        # Establish a connection to the database
        conn = DatabaseConnection.get_connection()
        cursor = conn.cursor()

        # Define the tables and their dependencies
        dependent_tables = [
            "telemetry",
            "laps",
            "results",
            "driver_sessions",
            "track_status",
            "race_control_messages",
            "weather_data",
        ]

        # Delete entries in dependent tables
        for table in dependent_tables:
            query = sql.SQL("DELETE FROM {} WHERE session_id = %s").format(sql.Identifier(table))
            cursor.execute(query, (session_id,))

        # Delete the session itself
        cursor.execute("DELETE FROM sessions WHERE id = %s", (session_id,))

        # Commit the transaction
        conn.commit()
        logger.info(f"Deleted all entries related to session_id: {session_id}")

    except (Exception, psycopg2.DatabaseError) as error:
        logger.error(f"Error: {error}")
        conn.rollback()
    finally:
        if cursor:
            cursor.close()
        DatabaseConnection.close_connection()
