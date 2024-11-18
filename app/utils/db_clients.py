import psycopg2
from psycopg2.extensions import connection as Connection
from supabase import Client, create_client

from app.utils.constants import SUPABASE_CONNECTION_STRING, SUPABASE_KEY, SUPABASE_URL
from app.utils.logger import logger


class SupabaseClient:
    _instance = None

    @classmethod
    def get_client(cls) -> Client:
        """
        Retrieves the Supabase client instance.

        This method attempts to create a Supabase client instance if it doesn't already exist.
        If the creation is successful, it logs a success message. If the creation fails, it logs an error message
        and exits the program.

        Returns:
        - Client: The Supabase client instance.
        """
        if cls._instance is None:
            try:
                cls._instance = create_client(SUPABASE_URL, SUPABASE_KEY)
                logger.info("Supabase init successful.")
            except Exception as e:
                logger.error(f"Failed to init Supabase client: {e}")
                exit(1)
        return cls._instance


class DatabaseConnection:
    _instance: Connection = None

    @classmethod
    def get_connection(cls) -> Connection:
        """
        Establishes a connection to the database if not already connected.

        This method attempts to connect to the database using the connection string defined in the constants.
        If the connection is successful, it logs a success message. If the connection fails, it logs an error message
        and exits the program.

        Returns:
        - Connection: The established database connection.
        """
        if cls._instance is None:
            try:
                cls._instance = psycopg2.connect(SUPABASE_CONNECTION_STRING)
                logger.info("Database connection established successfully.")
            except Exception as e:
                logger.error(f"Failed to connect to the database: {e}")
                exit(1)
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
            logger.info("Database connection closed.")
