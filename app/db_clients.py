# Built-in
import logging

# External
import psycopg2
from psycopg2.extensions import connection as Connection
from supabase import Client, create_client

# Project
from app.constants import SUPABASE_CONNECTION_STRING, SUPABASE_KEY, SUPABASE_URL


class SupabaseClient:
    _instance = None

    @classmethod
    def get_client(cls) -> Client:
        if cls._instance is None:
            try:
                cls._instance = create_client(SUPABASE_URL, SUPABASE_KEY)
                logging.info("Supabase init successful.")
            except Exception as e:
                logging.error(f"Failed to init Supabase client: {e}")
                exit(1)
        return cls._instance


class DatabaseConnection:
    _instance: Connection = None

    @classmethod
    def get_connection(cls) -> Connection:
        if cls._instance is None:
            try:
                cls._instance = psycopg2.connect(SUPABASE_CONNECTION_STRING)
                logging.info("Database connection established successfully.")
            except Exception as e:
                logging.error(f"Failed to connect to the database: {e}")
                exit(1)
        return cls._instance

    @classmethod
    def close_connection(cls):
        if cls._instance is not None:
            cls._instance.close()
            cls._instance = None
            logging.info("Database connection closed.")
