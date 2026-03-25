from __future__ import annotations

import uuid

import fastf1.core
from loguru import logger

from app.models import Event
from app.utils.constants import EVENTS_TABLE
from app.utils.utils import find_in_table, insert_into_table, remove_accents, sanitize_date


def insert_event_data(session: fastf1.core.Session):
    """
    Insert event data into the events table.

    Args:
    - session: The session object containing event data.

    Returns:
    - event_id: The generated event ID.
    """

    event_id = str(uuid.uuid4())
    event_date = session.event["EventDate"]
    date = sanitize_date(event_date)
    year = int(event_date.year)

    try:
        # Check for existing event
        existing_event = find_in_table(EVENTS_TABLE, date=date)
    except Exception as e:
        logger.error(f"Error finding event in table. Error: {e}")
        existing_event = []

    if existing_event and len(existing_event) > 0:
        logger.debug(
            f"Event data for {remove_accents(str(session.event['OfficialEventName']))} already exists. Skipping ingestion."  # noqa: E501
        )

        return str(existing_event[0]["id"])
    else:
        logger.info(f"Inserting event data for {remove_accents(str(session.event['OfficialEventName']))} ...")
        event_data = Event(
            id=event_id,
            round_number=int(session.event["RoundNumber"]),
            country=remove_accents(str(session.event["Country"])),
            location=remove_accents(str(session.event["Location"])),
            official_name=remove_accents(str(session.event["OfficialEventName"])),
            name=remove_accents(str(session.event["EventName"])),
            date=date,
            year=year,
            format=session.event["EventFormat"],
            f1_api_support=session.event["F1ApiSupport"],
        )
        try:
            insert_into_table(EVENTS_TABLE, event_data.model_dump())
        except Exception as e:
            logger.error(f"Error inserting event data. Error: {e}")
            return None
        logger.info(f"Event data insert successful for {remove_accents(str(session.event['OfficialEventName']))}.")

        return event_id


__all__ = ["insert_event_data"]
