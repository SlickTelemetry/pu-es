from __future__ import annotations

import uuid

import fastf1.core
from loguru import logger

from app.models import RaceControlMessage
from app.utils.utils import insert_into_table, safe_int, sanitize_date, validate_float


def insert_race_control_messages(session: fastf1.core.Session, session_id: str):
    """
    Inserts race control messages into the database.

    Args:
    - session: The session data containing race control messages.
    - session_id: The ID of the session.
    """

    if session.race_control_messages.empty:
        logger.warning("No race control messages available.")

        return

    race_control_messages_list = []
    for _, message in session.race_control_messages.iterrows():
        race_control_message_id = str(uuid.uuid4())
        flag = message.get("Flag", None)
        if flag is not None:
            flag = str(flag).strip().replace(" ", "_")

        race_control_message = RaceControlMessage(
            id=race_control_message_id,
            time=sanitize_date(message["Time"]),
            category=message.get("Category", None),
            message=message["Message"],
            status=message.get("Status", None),
            flag=flag,
            scope=message.get("Scope", None),
            sector=validate_float(message, "Sector"),
            racing_number=message.get("RacingNumber", None),
            lap=safe_int(message.get("Lap", None)),
            session_id=session_id,
        )
        race_control_messages_list.append(race_control_message.model_dump())

    # bulk insert
    logger.info("Inserting race control messages ...")
    try:
        insert_into_table("race_control_messages", race_control_messages_list)
    except Exception as e:
        logger.error(f"Error inserting race control messages: {e}")
        return
    logger.info("Race control messages insert successful.")


__all__ = ["insert_race_control_messages"]
