from __future__ import annotations

import uuid

import fastf1
from loguru import logger

from app.models import Schedule
from app.utils.constants import MAX_YEAR, MIN_YEAR, SCHEDULE_TABLE
from app.utils.utils import (
    find_in_table,
    get_jolpica_circuit_data,
    remove_accents,
    sanitize_date,
    sanitize_session_name,
    upsert_into_table,
)


def insert_event_schedule(years: list[int], all: bool) -> bool:
    """
    Insert event schedule data for all years into the database.

    Args:
    - years: A list of years for which event schedule data is to be inserted.

    Returns:
    - True if the operation is successful, False otherwise.
    """

    logger.info(f"Inserting event schedule data for {years} ...")

    if all:
        years = list(range(MIN_YEAR, MAX_YEAR + 1))

    for year in years:
        # Check if schedule data already exists for this year
        try:
            existing_schedule = find_in_table(SCHEDULE_TABLE, year=year)
            if existing_schedule and len(existing_schedule) > 0:
                logger.warning(f"Event schedule data for year {year} already exists. Skipping ingestion.")
                continue
        except Exception as e:
            logger.error(f"Error checking existing schedule data for year {year}. Error: {e}")
            # Continue with ingestion if check fails
            pass

        try:
            event_schedule = fastf1.get_event_schedule(year=year, include_testing=False)
            if event_schedule.empty:
                logger.warning(f"No event schedule data available for {year}.")
                continue

        except Exception as e:
            logger.error(f"Error fetching event schedule. Error: {e}")
            return False

        event_schedule_list = []
        for _, event in event_schedule.iterrows():
            event_id = str(uuid.uuid4())
            round_number = int(event["RoundNumber"])

            # Get latitude and longitude from Jolpica cache
            latitude = None
            longitude = None
            try:
                jolpica_circuit_data = get_jolpica_circuit_data(year, round_number)
                if jolpica_circuit_data and "location" in jolpica_circuit_data:
                    latitude = jolpica_circuit_data["location"].get("lat")
                    longitude = jolpica_circuit_data["location"].get("long")
            except Exception as e:
                logger.warning(
                    f"Failed to fetch circuit lat/long from Jolpica cache for year {year}, round {round_number}: {e}"
                )

            event_data = Schedule(
                id=event_id,
                round_number=round_number,
                year=year,
                country=remove_accents(str(event["Country"])),
                location=remove_accents(str(event["Location"])),
                official_event_name=remove_accents(str(event["OfficialEventName"])),
                event_date=sanitize_date(event["EventDate"]),
                event_name=remove_accents(str(event["EventName"])),
                event_format=event["EventFormat"],
                session1=sanitize_session_name(event["Session1"]),
                session1_date=sanitize_date(event["Session1Date"]),
                session1_date_utc=sanitize_date(event["Session1DateUtc"]),
                session2=sanitize_session_name(event["Session2"]),
                session2_date=sanitize_date(event["Session2Date"]),
                session2_date_utc=sanitize_date(event["Session2DateUtc"]),
                session3=sanitize_session_name(event["Session3"]),
                session3_date=sanitize_date(event["Session3Date"]),
                session3_date_utc=sanitize_date(event["Session3DateUtc"]),
                session4=sanitize_session_name(event["Session4"]),
                session4_date=sanitize_date(event["Session4Date"]),
                session4_date_utc=sanitize_date(event["Session4DateUtc"]),
                session5=sanitize_session_name(event["Session5"]),
                session5_date=sanitize_date(event["Session5Date"]),
                session5_date_utc=sanitize_date(event["Session5DateUtc"]),
                f1_api_support=event["F1ApiSupport"],
                latitude=latitude,
                longitude=longitude,
            )
            event_schedule_list.append(event_data.model_dump())

        # bulk upsert
        try:
            upsert_into_table(SCHEDULE_TABLE, event_schedule_list)
        except Exception as e:
            logger.error(f"Error inserting event schedule data for year {year}: {e}")
            return False
    logger.info(f"Event schedule data insert successful for {years}.")
    return True


__all__ = ["insert_event_schedule"]
