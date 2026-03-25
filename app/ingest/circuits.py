from __future__ import annotations

import json
import uuid

import fastf1.core
from loguru import logger

from app.models import Circuit
from app.utils.constants import CIRCUITS_TABLE, EXCLUDED_CASES
from app.utils.utils import (
    find_in_table,
    get_jolpica_circuit_data,
    insert_into_table,
    remove_accents,
    update_table,
)

from .sessions import load_session_data


def insert_circuit_data(session: fastf1.core.Session, year: int, grand_prix: int):
    """
    Inserts circuit data into the database.

    Args:
    - session: The session object containing the circuit information.
    - year: The year of the event.
    - grand_prix: The grand prix number of the event.

    Returns:
    - circuit_id: The ID of the inserted circuit.
    """

    circuit_id = str(uuid.uuid4())
    circuit_key = session.session_info["Meeting"]["Circuit"]["Key"]
    circuit_location = remove_accents(str(session.event["Location"]))

    # Check if circuit already exists
    try:
        existing_circuit = find_in_table(CIRCUITS_TABLE, year=year, f1_key=circuit_key)
    except Exception as e:
        logger.error(f"Error finding circuit in table. Error: {e}")
        existing_circuit = []

    if existing_circuit and len(existing_circuit) > 0:
        logger.debug(f"Circuit with F1 key {circuit_key} already exists. Skipping ingestion.")
        existing_circuit_id = existing_circuit[0]["id"]

        # Insert circuit details if they are not already set
        # https://slicktelemetry.atlassian.net/browse/PUES-33
        try:
            existing_details = existing_circuit[0].get("circuit_details")
        except Exception:
            existing_details = None

        # Only attempt an insert if details are missing
        if not existing_details:
            circuit_details = None
            try:
                # Try to build circuit details from sessions 2 through 5 if telemetry is available
                for session_number in range(2, 6):
                    if circuit_details:
                        break
                    try:
                        temp_session = load_session_data(year, grand_prix, session_number)
                        if temp_session is None:
                            continue
                        telemetry_data = temp_session.laps.pick_fastest().telemetry
                        if telemetry_data is None or telemetry_data.empty:
                            continue
                        xy_values = telemetry_data[["X", "Y"]]
                        circuit_info = temp_session.get_circuit_info()
                        circuit_details = {
                            "corners": circuit_info.corners.to_dict(orient="records"),
                            "marshal_lights": circuit_info.marshal_lights.to_dict(orient="records"),
                            "marshal_sectors": circuit_info.marshal_sectors.to_dict(orient="records"),
                            "rotation": -circuit_info.rotation,
                            "xy_values": xy_values.to_dict(orient="records"),
                        }
                    except Exception as inner_e:
                        logger.debug(f"Circuit details not available from session {session_number}. Error: {inner_e}")
            except Exception as e:
                logger.debug(f"Circuit details loop failed. Error: {e}")

            if circuit_details:
                try:
                    update_table(
                        CIRCUITS_TABLE,
                        {"circuit_details": circuit_details},
                        id=existing_circuit_id,
                    )
                    logger.warning(f"Updated circuit details for existing circuit id {existing_circuit_id}.")
                except Exception as e:
                    logger.error(f"Failed to update circuit details for circuit id {existing_circuit_id}. Error: {e}")

        return str(existing_circuit_id)
    else:
        logger.info(f"Inserting circuit data for {circuit_location} ...")

        latitude = None
        longitude = None

        circuit_name = circuit_location
        try:
            # Get circuit data from Jolpica standings cache (year + event/gp)
            jolpica_circuit_data = get_jolpica_circuit_data(year, grand_prix)
            if jolpica_circuit_data:
                if "circuitName" in jolpica_circuit_data and jolpica_circuit_data["circuitName"]:
                    circuit_name = str(jolpica_circuit_data["circuitName"]).strip()
                if "location" in jolpica_circuit_data:
                    latitude = jolpica_circuit_data["location"].get("lat")
                    longitude = jolpica_circuit_data["location"].get("long")
        except Exception as e:
            logger.error(f"Failed to fetch circuit data from Jolpica standings cache: {e}")

        circuit_details = None

        # Get track map data from Practice 1 if not a special case
        if (year, grand_prix) not in EXCLUDED_CASES:
            try:
                telemetry_data = session.laps.pick_fastest().telemetry
                xy_values = telemetry_data[["X", "Y"]]

                # Get circuit info and combine with XY values
                circuit_info = session.get_circuit_info()
                circuit_details = {
                    "corners": circuit_info.corners.to_dict(orient="records"),
                    "marshal_lights": circuit_info.marshal_lights.to_dict(orient="records"),
                    "marshal_sectors": circuit_info.marshal_sectors.to_dict(orient="records"),
                    "rotation": -circuit_info.rotation,
                    "xy_values": xy_values.to_dict(orient="records"),
                }
            except Exception as e:
                logger.warning(f"Error fetching circuit details for Practice 1: {e}")
                circuit_details = None

        circuit_data = Circuit(
            id=circuit_id,
            f1_key=circuit_key,
            name=circuit_name,
            country=remove_accents(str(session.event["Country"])),
            location=circuit_location,
            latitude=latitude,
            longitude=longitude,
            year=year,
            circuit_details=json.dumps(circuit_details) if circuit_details else None,
        )
        try:
            insert_into_table(CIRCUITS_TABLE, circuit_data.model_dump())
        except Exception as e:
            logger.error(f"Error inserting circuit data. Error: {e}")
            return None
        logger.info(f"Circuit data insert successful for {circuit_name}.")

        return circuit_id


__all__ = ["insert_circuit_data"]
