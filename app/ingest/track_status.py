from __future__ import annotations

import uuid

import fastf1.core
from loguru import logger

from app.models import TrackStatus
from app.utils.constants import TRACK_STATUS_TABLE
from app.utils.utils import convert_to_milliseconds, insert_into_table


def insert_track_status(session: fastf1.core.Session, session_id: str):
    """
    Insert track status data into the database.

    Args:
    - session: The session object containing track status data.
    - session_id: The ID of the session.
    """

    if session.track_status.empty:
        logger.warning("No track status data available.")

        return

    track_status_list = []
    for _, status in session.track_status.iterrows():
        track_status_id = str(uuid.uuid4())
        track_status_data = TrackStatus(
            id=track_status_id,
            session_time=convert_to_milliseconds(status["Time"]),
            status=status["Status"],
            message=status["Message"],
            session_id=session_id,
        )
        track_status_list.append(track_status_data.model_dump())

    # bulk insert
    logger.info("Inserting track status data ...")
    try:
        insert_into_table(TRACK_STATUS_TABLE, track_status_list)
    except Exception as e:
        logger.error(f"Error inserting track status data: {e}")
        return
    logger.info("Track status data insert successful.")


__all__ = ["insert_track_status"]
