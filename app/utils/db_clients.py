from typing import Optional

import psycopg
import sentry_sdk
from loguru import logger
from psycopg import Connection
from supabase import Client, create_client

from app.utils.constants import EVENTS_TABLE, SUPABASE_CONNECTION_STRING, SUPABASE_KEY, SUPABASE_URL


class SupabaseClient:
    _instance = None

    @classmethod
    def get_client(cls) -> Optional[Client]:
        """
        Retrieves the Supabase client instance.

        This method attempts to create a Supabase client instance if it doesn't already exist.
        If the creation is successful, it logs a success message. If the creation fails, it logs an error message
        and exits the program.

        Returns:
        - Client: The Supabase client instance.
        """

        if cls._instance is None:
            if SUPABASE_URL and SUPABASE_KEY:
                try:
                    cls._instance = create_client(SUPABASE_URL, SUPABASE_KEY)
                    logger.debug("Supabase init successful.")
                except Exception as e:
                    logger.error(f"Failed to init Supabase client: {e}")
                    sentry_sdk.capture_exception(e)
            else:
                logger.error("Supabase URL or Key is not set.")
                sentry_sdk.capture_message("Supabase URL or Key is not set.", level="error")

        return cls._instance


class DatabaseConnection:
    _instance: Optional[Connection] = None

    @classmethod
    def get_connection(cls) -> Optional[Connection]:
        """
        Establishes a connection to the database if not already connected.

        This method attempts to connect to the database using the connection string defined in the constants.
        If the connection is successful, it logs a success message. If the connection fails, it logs an error message.

        Returns:
        - Connection: The established database connection.
        """

        if cls._instance is None:
            if SUPABASE_CONNECTION_STRING:
                try:
                    cls._instance = psycopg.connect(SUPABASE_CONNECTION_STRING)
                    logger.debug("Database connection established successfully.")
                except Exception as e:
                    logger.error(f"Failed to connect to the database: {e}")
                    sentry_sdk.capture_exception(e)
            else:
                logger.error("Supabase connection string is not set.")
                sentry_sdk.capture_message("Supabase connection string is not set.", level="error")
        return cls._instance

    @classmethod
    def close_connection(cls):
        """
        Closes the database connection if it exists.

        This method checks if a database connection is currently active, closes it, and sets the instance to None.
        It also logs a message indicating that the connection has been closed.
        """

        if cls._instance is not None:
            cls._instance.close()
            cls._instance = None
            logger.debug("Database connection closed.")

    @classmethod
    def is_connected(cls) -> bool:
        """
        Checks if a database connection is currently active.

        Returns:
        - bool: True if a database connection is active, False otherwise.
        """

        return cls._instance is not None

    # verify database access by performing a simple query
    @classmethod
    def verify_access(cls) -> bool:
        """
        Verifies database access by performing a simple query.

        This method attempts to execute a simple query to verify that the database connection is active.
        If the query is successful, it logs a success message. If the query fails, it logs an error message.

        Returns:
        - bool: True if the query was successful, False otherwise.
        """

        connection = cls.get_connection()
        if connection is not None:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        f"""
                        SELECT EXISTS (
                            SELECT FROM information_schema.tables 
                            WHERE table_schema = 'public' 
                            AND table_name = '{EVENTS_TABLE}'
                        );
                    """
                    )
                    result = cursor.fetchone()
                    if result and result[0]:
                        logger.debug("Database access verified.")
                        return True
                    else:
                        logger.error("Database access verification failed.")
                        sentry_sdk.capture_message("Database access verification failed.", level="error")
                        return False
            except Exception as e:
                logger.error(f"Failed to verify database access: {e}")
                sentry_sdk.capture_exception(e)
                return False

        return False
