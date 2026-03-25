from __future__ import annotations

import json
import uuid

import fastf1.core
from loguru import logger

from app.models import Constructor
from app.utils.constants import CONSTRUCTORS_TABLE
from app.utils.utils import find_in_table, insert_into_table, remove_accents

_constructor_overrides = None


def _load_constructor_overrides() -> dict:
    """
    Load constructor overrides from a JSON file.
    """

    global _constructor_overrides
    path = "app/assets/missing_constructors.json"
    try:
        with open(path, "r", encoding="utf-8") as f:
            _constructor_overrides = json.load(f)
    except Exception:
        _constructor_overrides = {}
    return _constructor_overrides


def _get_override_ergast_id(session: fastf1.core.Session, drv: str, driver_info: dict) -> str | None:
    """
    Get the overridden constructor ergast ID for a driver in a session.
    Args:
    - session: The session object.
    - drv: The driver number.
    - driver_info: The driver information dictionary.

    Returns:
    - The overridden constructor ergast ID if found, else None.
    """

    overrides = _load_constructor_overrides()
    year = str(session.event.EventDate.year)
    round_num = str(session.event.RoundNumber)
    session_name = str(session.name)

    # prefer driver number, then full name
    candidates = []
    if drv is not None:
        candidates.append(str(drv))
    full_name = remove_accents(str(driver_info.get("FullName", "") or ""))
    if full_name:
        if full_name.lower() == "nyck de vries":
            full_name = "Nyck de Vries"
        candidates.append(full_name)

    try:
        session_overrides = overrides.get(year, {}).get(round_num, {}).get(session_name, [])
        for entry in session_overrides:
            if ("driver_number" in entry and str(entry["driver_number"]) in candidates) or (
                "driver_full_name" in entry and remove_accents(str(entry["driver_full_name"])) in candidates
            ):
                return str(entry.get("constructor_ergast_id")) or None
    except Exception:
        return None

    return None


def insert_constructors(session: fastf1.core.Session, year: int, grand_prix: int, session_number: int):
    """
    Insert constructors into the 'constructors' table.

    Args:
    - session: The session object containing the results.
    - year: The year of the event.
    - grand_prix: The grand prix number of the event.
    - session_number: The number of the session.

    Returns:
    - constructor_map: A dictionary mapping constructor names to constructor IDs.
    """

    # replace nan with "red_bull" in rows with TeamName = Red Bull Racing in session.results for 2023 round 22 session 1
    # https://slicktelemetry.atlassian.net/browse/PUES-22
    if year == 2023 and grand_prix == 22 and session_number == 1:
        session.results.loc[session.results["TeamName"] == "Red Bull Racing", "TeamId"] = session.results.loc[
            session.results["TeamName"] == "Red Bull Racing", "TeamId"
        ].replace("nan", "red_bull")

    # replace nan with "aston_martin" in rows with TeamName = Aston Martin in session.results for 2025 round 24 session 1 # noqa: E501
    # https://slicktelemetry.atlassian.net/browse/PUES-22
    if year == 2025 and grand_prix == 24 and session_number == 1:
        session.results.loc[session.results["TeamName"] == "Aston Martin", "TeamId"] = session.results.loc[
            session.results["TeamName"] == "Aston Martin", "TeamId"
        ].replace("nan", "aston_martin")

    # Filter out rows using boolean indexing
    constructor_ids = session.results["TeamId"][
        (session.results["TeamId"] != "nan") & (session.results["TeamId"] != "None") & (session.results["TeamId"] != "")
    ].unique()

    if year < 2026 and len(constructor_ids) != 10:
        logger.warning(
            f"{len(constructor_ids)} constructors found in session results for year {year}. Expected 10."  # noqa: E501
        )
    elif year >= 2026 and len(constructor_ids) != 11:
        logger.warning(
            f"{len(constructor_ids)} constructors found in session results for year {year}. Expected 11."  # noqa: E501
        )

    constructor_map = {}  # Maps constructor name to constructor ID
    constructor_data_list = []

    if len(constructor_ids) > 0:
        for constructor_ergast_id in constructor_ids:
            constructor_id = str(uuid.uuid4())

            constructor_row = session.results[session.results["TeamId"] == constructor_ergast_id].iloc[0]
            constructor_name = constructor_row.get("TeamName", None)
            color = constructor_row.get("TeamColor", None)

            # Check if constructor already exists
            try:
                existing_constructor_by_ergast_id = find_in_table(
                    CONSTRUCTORS_TABLE,
                    year=year,
                    ergast_id=constructor_ergast_id,
                )
            except Exception as e:
                logger.error(f"Error finding constructor in table. Error: {e}")
                existing_constructor_by_ergast_id = []

            if existing_constructor_by_ergast_id and len(existing_constructor_by_ergast_id) > 0:
                constructor_map[constructor_ergast_id] = existing_constructor_by_ergast_id[0]["id"]
                logger.debug(
                    f"Constructor with name {remove_accents(str(constructor_name))} already exists. Skipping ingestion."
                )
            else:
                constructor_map[constructor_ergast_id] = constructor_id
                constructor_data = Constructor(
                    id=constructor_id,
                    name=remove_accents(str(constructor_name)),
                    color=color,
                    ergast_id=constructor_ergast_id,
                    start_year=None,
                    engine=None,
                    nationality=None,
                    year=year,
                )
                constructor_data_list.append(constructor_data.model_dump())

        # bulk insert if there are any new constructors
        if len(constructor_data_list) > 0:
            logger.info("Inserting constructor data ...")
            try:
                insert_into_table(CONSTRUCTORS_TABLE, constructor_data_list)
            except Exception as e:
                logger.error(f"Error inserting constructor data. Error: {e}")
            logger.info("Constructor data insert successful.")
    else:
        logger.warning("No constructor data found.")

    return constructor_map


__all__ = ["insert_constructors", "_get_override_ergast_id"]
