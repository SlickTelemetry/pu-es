from __future__ import annotations

import uuid

import fastf1.core
from loguru import logger

from app.models import Session
from app.utils.constants import SESSIONS_TABLE
from app.utils.utils import check_round_exists, insert_into_table, sanitize_date


def load_session_data(year: int, grand_prix: int, session_number: int):
    """
    Load session data for a given year, grand prix, and session number.

    Args:
    - year: The year of the session.
    - grand_prix: The name of the grand prix.
    - session_number: The number of the session.

    Returns:
    - session: The loaded session data.
    """

    try:
        if check_round_exists(year, grand_prix):
            import fastf1

            session = fastf1.get_session(year, grand_prix, session_number)
            session.load()

            if session.session_start_time is None:
                logger.warning(
                    f"No session start time available for {session.name}. The session most likely never started."
                )
                return None

            return session
        else:
            logger.warning(f"No data available for round {grand_prix} in the year {year}.")
            return None
    except Exception as e:
        logger.warning(f"Failed to load session data. Error: {e}")
        return None


def insert_session_data(session: fastf1.core.Session, event_id: str, circuit_id: str, session_number: int):
    """
    Insert session data into the database.

    Args:
    - session: The session object containing the session data.
    - event_id: The ID of the event associated with the session.
    - circuit_id: The ID of the circuit associated with the session.
    - session_number: The number of the session.

    Returns:
    - session_id: The ID of the inserted session.
    """

    logger.info(f"Inserting session data for {session.name} ...")

    session_id = str(uuid.uuid4())
    name = str(session.name).strip().replace(" ", "_")
    scheduled_start_time = session.event[f"Session{session_number}Date"]
    scheduled_start_time_utc = session.event[f"Session{session_number}DateUtc"]

    session_data = Session(
        id=session_id,
        date=sanitize_date(session.date),
        name=name,
        scheduled_start_time=sanitize_date(scheduled_start_time),
        scheduled_start_time_utc=sanitize_date(scheduled_start_time_utc),
        start_time=session.session_start_time.total_seconds(),
        total_laps=session.total_laps,
        event_id=event_id,
        circuit_id=circuit_id,
    )

    try:
        insert_into_table(SESSIONS_TABLE, session_data.model_dump())
    except Exception as e:
        logger.error(f"Error inserting session data. Error: {e}")
        return None
    logger.info(f"Session data insert successful for {session.name}.")

    return session_id


__all__ = ["load_session_data", "insert_session_data"]
