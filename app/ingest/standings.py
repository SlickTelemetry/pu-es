from __future__ import annotations

import uuid

from loguru import logger

from app.models import ConstructorStanding, DriverStanding
from app.utils.constants import CONSTRUCTOR_STANDINGS_TABLE, DRIVER_STANDINGS_TABLE
from app.utils.utils import (
    find_in_table,
    get_jolpica_constructor_standings,
    get_jolpica_driver_standings,
    insert_into_table,
    remove_accents,
)


def insert_standings(year: int, grand_prix: int):
    """
    Inserts the driver and constructors standings data.
    """

    try:
        # Check if driver standings already exist
        existing_driver_standings = find_in_table(DRIVER_STANDINGS_TABLE, season=year, round=grand_prix)
        if existing_driver_standings and len(existing_driver_standings) > 0:
            logger.debug("Driver standings already exist. Skipping ingestion.")
        else:
            logger.info("Inserting driver standings data ...")

            # Get driver standings from Jolpica cache
            driver_standings_data = get_jolpica_driver_standings(year, grand_prix)

            for driver_standing in driver_standings_data:
                driver_id = driver_standing.get("driverId")
                driver_full_name = driver_standing.get("givenName", "") + " " + driver_standing.get("familyName", "")

                # Name mismatch in Jolpica standings and FastF1 for 2026
                # (Andrea Kimi Antonelli vs Kimi Antonelli respectively)
                # https://slicktelemetry.atlassian.net/browse/PUES-1
                if year == 2026 and driver_full_name.lower() == "andrea kimi antonelli":
                    driver_full_name = "Kimi Antonelli"

                driver_standing_obj = DriverStanding(
                    id=str(uuid.uuid4()),
                    position=driver_standing.get("position"),
                    position_text=str(driver_standing.get("positionText", "")),
                    points=float(driver_standing.get("points", 0)),
                    wins=int(driver_standing.get("wins", 0)),
                    season=year,
                    round=grand_prix,
                    driver_id=str(driver_id) if driver_id else "",
                    driver_full_name=remove_accents(str(driver_full_name)),
                )

                try:
                    insert_into_table(DRIVER_STANDINGS_TABLE, driver_standing_obj.model_dump())
                except Exception as e:
                    logger.error(f"Error inserting driver standings data for driver {driver_id}. Error: {e}")

            logger.info("Driver standings data insert successful.")
    except Exception as e:
        logger.error(f"Error inserting driver standings data: {e}")

    try:
        # Check if constructor standings already exist
        existing_constructor_standings = find_in_table(CONSTRUCTOR_STANDINGS_TABLE, season=year, round=grand_prix)
        if existing_constructor_standings and len(existing_constructor_standings) > 0:
            logger.debug("Constructor standings already exist. Skipping ingestion.")
        else:
            logger.info("Inserting constructor standings data ...")

            # Get constructor standings from Jolpica cache
            constructor_standings_data = get_jolpica_constructor_standings(year, grand_prix)

            for constructor_standing in constructor_standings_data:
                constructor_id = constructor_standing.get("constructorId")

                constructor_standing_obj = ConstructorStanding(
                    id=str(uuid.uuid4()),
                    position=constructor_standing.get("position"),
                    position_text=str(constructor_standing.get("positionText", "")),
                    points=float(constructor_standing.get("points", 0)),
                    wins=int(constructor_standing.get("wins", 0)),
                    season=year,
                    round=grand_prix,
                    constructor_id=str(constructor_id) if constructor_id else "",
                )

                try:
                    insert_into_table(CONSTRUCTOR_STANDINGS_TABLE, constructor_standing_obj.model_dump())
                except Exception as e:
                    logger.error(
                        f"Error inserting constructor standings data for constructor {constructor_id}. Error: {e}"
                    )

            logger.info("Constructor standings data insert successful.")
    except Exception as e:
        logger.error(f"Error inserting constructor standings data. Error: {e}")


__all__ = ["insert_standings"]
