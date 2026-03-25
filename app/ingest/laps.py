from __future__ import annotations

import uuid

import fastf1.core
import pandas as pd
from loguru import logger

from app.models import Lap
from app.utils.constants import LAPS_TABLE
from app.utils.utils import (
    convert_to_milliseconds,
    insert_into_table,
    read_jolpica_cache_laps,
    sanitize_date,
    validate_float,
)

from .common import _should_exclude_lap1


def insert_laps_data(session: fastf1.core.Session, driver_session_map: dict) -> dict:
    """
    Insert laps data into the database.

    Args:
    - session: The session object containing laps data.
    - driver_session_map: A dictionary mapping driver numbers to driver session IDs.
    """

    lap_id_map: dict[tuple[int, int], str] = {}

    try:
        laps = session.laps
        if laps.empty:
            logger.warning("No lap data available. Skipping ingestion.")

            return lap_id_map
    except Exception as e:
        logger.warning(f"Error fetching lap data. Skipping ingestion. Error: {e}")

        return lap_id_map

    laps = laps.reset_index(drop=True)

    exclude_lap1 = _should_exclude_lap1(session)

    # Jolpica laps cache is only available for race sessions (session #5); use it when present
    # for more accurate lap times and positions, keyed by (jolpica_driver_id, lap_number).
    jolpica_lookup: dict[tuple[str, int], dict] = {}
    driver_number_to_jolpica_id: dict = {}
    if session.name == "Race":
        year = session.event.EventDate.year
        round_number = session.event.RoundNumber
        round_data = read_jolpica_cache_laps(year, round_number)
        if round_data:
            for key, value in round_data.items():
                if key in ("date", "time"):
                    continue
                try:
                    lap_num = int(key)
                except (ValueError, TypeError):
                    continue
                if not isinstance(value, list):
                    continue
                for entry in value:
                    driver_id = entry.get("driverId")
                    if not driver_id:
                        continue
                    driver_id = str(driver_id).lower()
                    t = entry.get("time")
                    time_ms = convert_to_milliseconds(t) if t else None
                    pos = entry.get("position")
                    jolpica_lookup[(driver_id, lap_num)] = {"time_ms": time_ms, "position": pos}
            for drv in laps["DriverNumber"].unique():
                try:
                    info = session.get_driver(drv)
                    did = info.get("DriverId") or info.get("Abbreviation")
                    if did and str(did) != "nan":
                        driver_number_to_jolpica_id[drv] = str(did).lower()
                except Exception:
                    pass
            if jolpica_lookup:
                logger.debug(
                    f"Using jolpica laps cache for race (year={year}, round={round_number}) "
                    f"with {len(jolpica_lookup)} lap entries."
                )

    lap_data_list = []
    for _, lap in laps.iterrows():
        driver_number = lap["DriverNumber"]
        driver_session_id = str(driver_session_map.get(driver_number))

        # Parse lap number once so we can filter out problematic laps.
        # https://slicktelemetry.atlassian.net/browse/PUES-7
        lap_number_int = None
        try:
            lap_number_int = int(lap["LapNumber"])
        except Exception:
            # If parsing fails, we still attempt ingestion below (existing code assumes LapNumber is castable).
            pass

        if exclude_lap1 and lap_number_int == 1:
            continue

        lap_id = str(uuid.uuid4())

        # Build mapping (driver_number, lap_number) -> lap_id so telemetry rows
        # can be linked to the correct lap without re-querying the database.
        if lap_number_int is not None:
            try:
                driver_number_int = int(driver_number)
                lap_id_map[(driver_number_int, lap_number_int)] = lap_id
            except Exception:
                # If parsing fails, we still insert the lap but won't be able to map telemetry rows to it.
                logger.warning(f"Unable to map lap id for driver={driver_number}, lap={lap.get('LapNumber')}")

        lap_time_ms = convert_to_milliseconds(lap["LapTime"])
        position_val = validate_float(lap, "Position")
        if jolpica_lookup and driver_number_to_jolpica_id and lap_number_int is not None:
            jolpica_driver_id = driver_number_to_jolpica_id.get(driver_number)
            if jolpica_driver_id:
                lookup_key = (jolpica_driver_id, lap_number_int)
                if lookup_key in jolpica_lookup:
                    j = jolpica_lookup[lookup_key]
                    if j.get("time_ms") is not None:
                        lap_time_ms = j["time_ms"]
                    if j.get("position") is not None:
                        position_val = float(j["position"])

        lap_data = Lap(
            id=lap_id,
            session_time=convert_to_milliseconds(lap["Time"]),
            lap_time=lap_time_ms,
            lap_number=int(lap["LapNumber"]),
            stint=validate_float(lap, "Stint"),
            pitout_time=convert_to_milliseconds(lap["PitOutTime"]),
            pitin_time=convert_to_milliseconds(lap["PitInTime"]),
            sector1=convert_to_milliseconds(lap["Sector1Time"]),
            sector2=convert_to_milliseconds(lap["Sector2Time"]),
            sector3=convert_to_milliseconds(lap["Sector3Time"]),
            sector1_ts=convert_to_milliseconds(lap["Sector1SessionTime"]),
            sector2_ts=convert_to_milliseconds(lap["Sector2SessionTime"]),
            sector3_ts=convert_to_milliseconds(lap["Sector3SessionTime"]),
            speed_trap_sector1=(float(lap["SpeedI1"]) if pd.notnull(lap["SpeedI1"]) else None),
            speed_trap_sector2=(float(lap["SpeedI2"]) if pd.notnull(lap["SpeedI2"]) else None),
            speed_trap_fastest_lap=(float(lap["SpeedFL"]) if pd.notnull(lap["SpeedFL"]) else None),
            speed_trap_straight=(float(lap["SpeedST"]) if pd.notnull(lap["SpeedST"]) else None),
            is_personal_best=bool(lap["IsPersonalBest"]),
            compound="UNKNOWN",
            tyre_life=int(lap["TyreLife"]) if pd.notnull(lap["TyreLife"]) else None,
            fresh_tyre=bool(lap["FreshTyre"]) if pd.notnull(lap["FreshTyre"]) else None,
            lap_start_time=convert_to_milliseconds(lap["LapStartTime"]),
            lap_start_date=sanitize_date(lap["LapStartDate"]),
            track_status=lap["TrackStatus"],
            position=position_val,
            deleted=bool(lap["Deleted"]),
            deleted_reason=lap["DeletedReason"] if not pd.isnull(lap["DeletedReason"]) else None,
            fastf1_generated=bool(lap["FastF1Generated"]),
            is_accurate=bool(lap["IsAccurate"]),
            driver_session_id=driver_session_id,
        )

        # Set the compound value separately
        if not lap["Compound"] or lap["Compound"] == "nan" or lap["Compound"] == "None" or pd.isnull(lap["Compound"]):
            lap_data.compound = "UNKNOWN"
        else:
            try:
                lap_data.compound = lap["Compound"]
            except Exception:
                lap_data.compound = "UNKNOWN"

        lap_data_list.append(lap_data.model_dump())

    # bulk insert
    logger.info("Inserting laps data ...")
    try:
        insert_into_table(LAPS_TABLE, lap_data_list)
    except Exception as e:
        logger.error(f"Error inserting laps data: {e}")
        return lap_id_map
    logger.info("Laps data insert successful.")

    # Return in-memory mapping so callers can attach lap_id to telemetry rows.
    return lap_id_map


__all__ = ["_should_exclude_lap1", "insert_laps_data"]
