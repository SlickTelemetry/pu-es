from __future__ import annotations

import uuid

import fastf1.core
from loguru import logger

from app.models import Result
from app.utils.constants import RESULTS_TABLE
from app.utils.utils import convert_to_milliseconds, insert_into_table, validate_float

from .common import _filter_session_results


def insert_results(session: fastf1.core.Session, driver_session_map: dict):
    """
    Inserts the results data into the 'results' table.

    Args:
    - session: The session data.
    - driver_session_map: A dictionary mapping driver numbers to driver session IDs.
    """

    if session.results.empty:
        logger.error("No results data available.")

        return

    if session.event.EventDate.year < 2026 and len(session.results) != 20:
        logger.warning(
            f"{len(session.results)} driver results found in session results for year {session.event.EventDate.year}. Expected 20."  # noqa: E501
        )
    elif session.event.EventDate.year >= 2026 and len(session.results) != 22:
        logger.warning(
            f"{len(session.results)} driver results found in session results for year {session.event.EventDate.year}. Expected 22."  # noqa: E501
        )

    results_list = []

    filtered_results = _filter_session_results(session, session.results)

    for _, result in filtered_results.iterrows():
        # Check if DriverNumber is between 1 and 99
        if not (1 <= int(result["DriverNumber"]) <= 99):
            logger.warning(f"Driver number {result['DriverNumber']} is not valid. Skipping ingestion.")
            continue

        result_id = str(uuid.uuid4())
        driver_session_id = str(driver_session_map.get(result["DriverNumber"]))

        result_data = Result(
            id=result_id,
            finishing_position=validate_float(result, "Position"),
            classified_position=result["ClassifiedPosition"],
            grid_position=validate_float(result, "GridPosition"),
            q1_time=convert_to_milliseconds(result.get("Q1")),
            q2_time=convert_to_milliseconds(result.get("Q2")),
            q3_time=convert_to_milliseconds(result.get("Q3")),
            total_race_time=convert_to_milliseconds(result.get("Time")),
            status=result["Status"],
            points=validate_float(result, "Points"),
            laps=validate_float(result, "Laps"),
            driver_session_id=driver_session_id,
        )
        results_list.append(result_data.model_dump())

    # bulk insert
    logger.info("Inserting results data ...")
    try:
        insert_into_table(RESULTS_TABLE, results_list)
    except Exception as e:
        logger.error(f"Error inserting results data: {e}")
        return
    logger.info("Results data insert successful.")


__all__ = ["insert_results"]
