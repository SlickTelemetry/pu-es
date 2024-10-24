# Built-in
import logging
import math

# External
import pandas as pd
import psycopg2
from psycopg2 import sql
from supabase import Client

# Project
from app.constants import SUPABASE_CONNECTION_STRING


def verify_database_access(supabase: Client):
    """
    Verifies if the database is accessible by performing a simple query.

    Args:
    - supabase (Client): An instance of the Supabase client.

    Raises:
    - Exception: If the database is not accessible, an exception is logged.
    """

    try:
        # Perform a simple query to check if the database is accessible
        supabase.table("events").select("*").limit(1).execute()
    except Exception as e:
        logging.error(f"Database is not accessible: {e}")


def convert_to_milliseconds(time_str: str):
    """
    Converts a time string to milliseconds.

    Args:
    - time_str (str): The time string to be converted.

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
    - text (dict): The dictionary containing the value to be validated.
    - key (str): The key of the value to be validated.

    Returns:
    - float or None: The validated float value, or None if the value is None or NaN.
    """

    value = text.get(key, None)
    if value is None or (isinstance(value, float) and math.isnan(value)):
        value = None
    return value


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
        conn = psycopg2.connect(SUPABASE_CONNECTION_STRING)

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
        if conn:
            conn.close()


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
        conn = psycopg2.connect(SUPABASE_CONNECTION_STRING)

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
        if conn:
            conn.close()
