from __future__ import annotations

import time

import fastf1.core
import pandas as pd
from loguru import logger

from app.utils.constants import TELEMETRY_DATA_UPLOAD_BATCH_SIZE
from app.utils.utils import bulk_insert_telemetry_data, convert_to_milliseconds, format_duration_dhms

from .common import _should_exclude_lap1


def insert_telemetry_data_binning(
    session: fastf1.core.Session,
    driver_session_map: dict,
    lap_id_map: dict,
):
    """
    Insert telemetry data into the database using a binning strategy.
    """

    all_laps = session.laps
    if all_laps.empty:
        logger.warning("No lap data found for any driver.")
        return

    exclude_lap1 = _should_exclude_lap1(session)

    # Group laps by driver and fetch telemetry data for each driver in one go.
    # We then assign lap numbers and lap_ids in a vectorized way using
    # SessionTime and the per-driver lap start times.
    grouped = all_laps.groupby("DriverNumber")

    telemetry_dfs: list[tuple[int, pd.DataFrame]] = []
    total_rows = 0

    for drv, laps_df in grouped:
        try:
            driver_number_int = int(drv)
        except Exception:
            logger.warning(f"Skipping driver {drv}; invalid DriverNumber.")
            continue

        # Fetch telemetry for all laps of this driver in one call.
        try:
            tel_data = laps_df.get_telemetry().reset_index(drop=True)
        except Exception as e:
            logger.warning(f"Skipping driver {drv}, unable to fetch telemetry. Error: {e}")
            continue

        if tel_data is None or tel_data.empty:
            logger.warning(f"No telemetry rows for driver {drv}.")
            continue

        # Build per-lap start times and use pd.cut to assign LapNumber to each
        # telemetry row based on SessionTime.
        drv_laps = laps_df.sort_values("LapNumber")
        # Lap start times in milliseconds
        lap_starts_ms = drv_laps["Time"].apply(convert_to_milliseconds)
        # Filter out laps without a valid start time
        valid_mask = lap_starts_ms.notna()
        lap_starts_ms = lap_starts_ms[valid_mask].astype(float)
        lap_numbers = drv_laps.loc[valid_mask, "LapNumber"].astype(int).tolist()

        if not lap_numbers:
            logger.warning(f"No valid lap start times for driver {drv}; skipping telemetry mapping.")
            continue

        # Build bin edges: [start_1, start_2, ..., start_n, last_start + large_delta]
        # so that each telemetry sample falls into exactly one lap bin.
        edges = lap_starts_ms.tolist()
        last_edge = edges[-1]
        edges.append(last_edge + 10 * 60_000)  # +10 minutes as a generous upper bound

        try:
            # Convert SessionTime to milliseconds
            tel_session_ms = tel_data["SessionTime"].dt.total_seconds() * 1000
            tel_lap_numbers = pd.cut(
                tel_session_ms,
                bins=edges,
                labels=lap_numbers,
                right=False,
            )
            tel_data = tel_data.copy()
            tel_data["LapNumber"] = tel_lap_numbers.astype("Int64")
        except Exception as e:
            logger.warning(f"Failed to assign LapNumber for driver {drv} telemetry. Error: {e}")
            continue

        if exclude_lap1:
            # Exclude all telemetry rows that were mapped to lap 1.
            tel_data = tel_data.loc[tel_data["LapNumber"].isna() | (tel_data["LapNumber"] != 1)].copy()

        # Map LapNumber -> lap_id using the in-memory lap_id_map
        def _map_lap_id(ln: pd._libs.missing.NAType | int | float) -> str | None:
            if pd.isna(ln):
                return None
            try:
                return lap_id_map.get((driver_number_int, int(ln)))
            except Exception:
                return None

        tel_data["lap_id"] = tel_data["LapNumber"].apply(_map_lap_id)

        telemetry_dfs.append((driver_number_int, tel_data))
        total_rows += len(tel_data)

    if total_rows == 0:
        logger.warning("No telemetry data found for any driver.")
        return

    logger.info(f"Inserting telemetry data - {total_rows} rows ...")
    start_time = time.time()
    inserted_rows = 0
    telemetry_records = []

    for drv, tel_data in telemetry_dfs:
        # driver_session_map keys are driver numbers as in FastF1 (often strings)
        drv_key = drv if drv in driver_session_map else str(drv)
        if drv_key not in driver_session_map:
            logger.error(f"Driver {drv} not found in driver_session_map.")
            continue

        driver_session_id = driver_session_map[drv_key]
        tel_data = tel_data.copy()
        tel_data["driver_session_id"] = driver_session_id

        # Vectorized conversion and sanitization
        tel_data = tel_data.assign(
            # Convert "Date" (which can be NaT, null, or "nan") to ISO strings
            date_iso=lambda df: pd.to_datetime(df["Date"], errors="coerce").dt.strftime("%Y-%m-%dT%H:%M:%S"),
            # Convert times in numeric columns; invalid values become NaN
            session_time_ms=lambda df: df["SessionTime"].dt.total_seconds() * 1000,
            time_ms=lambda df: df["Time"].dt.total_seconds() * 1000,
            # Sanitize "Source" column: if null, "nan", or empty then set to None
            source_sanitized=lambda df: df["Source"].mask(
                df["Source"].isnull() | (df["Source"] == "nan") | (df["Source"] == ""), None
            ),
            # Other string fields – default to empty string if NaN
            driver_ahead_str=lambda df: df["DriverAhead"].fillna("").astype(str),
            status_str=lambda df: df["Status"].fillna("").astype(str),
            # Numeric conversions – invalid values become NaN
            distance_to_driver_ahead_float=lambda df: pd.to_numeric(df["DistanceToDriverAhead"], errors="coerce"),
            distance_float=lambda df: pd.to_numeric(df["Distance"], errors="coerce"),
            relative_distance_float=lambda df: pd.to_numeric(df["RelativeDistance"], errors="coerce"),
            x_float=lambda df: pd.to_numeric(df["X"], errors="coerce"),
            y_float=lambda df: pd.to_numeric(df["Y"], errors="coerce"),
            z_float=lambda df: pd.to_numeric(df["Z"], errors="coerce"),
            speed_float=lambda df: pd.to_numeric(df["Speed"], errors="coerce"),
            drs_int=lambda df: pd.to_numeric(df["DRS"], errors="coerce", downcast="integer"),
            # Round the RPM value before converting to a nullable integer to avoid decimals in the output.
            rpm_int=lambda df: pd.to_numeric(df["RPM"], errors="coerce").round().astype("Int64"),
            gear_int=lambda df: pd.to_numeric(df["nGear"], errors="coerce", downcast="integer"),
            throttle_float=lambda df: pd.to_numeric(df["Throttle"], errors="coerce"),
            # Convert Brake to boolean – note that .astype(bool) coerces non-zero/True values properly.
            brake_bool=lambda df: df["Brake"].astype(bool),
        )

        # lap_id is already attached per row from the per-lap iteration above.
        lap_ids = tel_data["lap_id"].tolist() if "lap_id" in tel_data.columns else [None] * len(tel_data)

        # Assemble final dataframe with column names matching the Telemetry model
        df_final = pd.DataFrame(
            {
                "date": tel_data["date_iso"],
                "session_time": tel_data["session_time_ms"],
                "time": tel_data["time_ms"],
                "source": tel_data["source_sanitized"],
                "driver_ahead": tel_data["driver_ahead_str"],
                "distance_to_driver_ahead": tel_data["distance_to_driver_ahead_float"],
                "distance": tel_data["distance_float"],
                "relative_distance": tel_data["relative_distance_float"],
                "x": tel_data["x_float"],
                "y": tel_data["y_float"],
                "z": tel_data["z_float"],
                "status": tel_data["status_str"],
                "speed": tel_data["speed_float"],
                "drs": tel_data["drs_int"],
                "rpm": tel_data["rpm_int"],
                "gear": tel_data["gear_int"],
                "throttle": tel_data["throttle_float"],
                "brake": tel_data["brake_bool"],
                "driver_session_id": tel_data["driver_session_id"],
                "lap_id": lap_ids,
            }
        )

        telemetry_records.extend(df_final.to_dict(orient="records"))

        if len(telemetry_records) >= TELEMETRY_DATA_UPLOAD_BATCH_SIZE:
            bulk_insert_telemetry_data(telemetry_records)
            inserted_rows += len(telemetry_records)
            logger.debug(f"{inserted_rows}/{total_rows} rows inserted.")
            telemetry_records = []

    if telemetry_records:
        bulk_insert_telemetry_data(telemetry_records)
        inserted_rows += len(telemetry_records)
        logger.debug(f"{inserted_rows}/{total_rows} rows inserted.")

    logger.info("Telemetry data insert successful.")
    time_taken = time.time() - start_time
    logger.info(f"Telemetry data inserted in {format_duration_dhms(time_taken)}")


def insert_telemetry_data_per_lap(
    session: fastf1.core.Session,
    driver_session_map: dict,
    lap_id_map: dict,
):
    """
    Insert telemetry data using a per-lap approach.
    """

    all_laps = session.laps
    if all_laps.empty:
        logger.warning("No lap data found for any driver.")
        return

    exclude_lap1 = _should_exclude_lap1(session)

    # Group laps by driver
    grouped = all_laps.groupby("DriverNumber")

    total_rows = 0
    telemetry_records = []
    start_time = time.time()

    for drv, laps_df in grouped:
        try:
            driver_number_int = int(drv)
        except Exception:
            logger.warning(f"Skipping driver {drv}; invalid DriverNumber.")
            continue

        # Get driver session ID
        drv_key = drv if drv in driver_session_map else str(drv)
        if drv_key not in driver_session_map:
            logger.warning(f"Driver {drv} not found in driver_session_map. Skipping.")
            continue

        driver_session_id = driver_session_map[drv_key]

        # Iterate through each lap for this driver and fetch telemetry individually
        for _, lap_row in laps_df.iterrows():
            lap_number = None
            try:
                lap_number = int(lap_row["LapNumber"])

                if exclude_lap1 and lap_number == 1:
                    continue

                # FastF1 Lap objects have get_telemetry() method directly
                # Try to call it on the lap_row itself (which is a Lap object or Series)
                try:
                    tel_data = lap_row.get_telemetry()
                except (AttributeError, TypeError):
                    # If that fails, try to access via 'obj' column
                    if "obj" in lap_row.index:
                        lap_obj = lap_row["obj"]
                        tel_data = lap_obj.get_telemetry()
                    else:
                        logger.debug(
                            f"Cannot get telemetry for driver {drv}, lap {lap_number}. Lap object structure unknown."
                        )
                        continue

                if tel_data is None or tel_data.empty:
                    logger.warning(f"No telemetry for driver {drv}, lap {lap_number}")
                    continue

                # Reset index to convert MultiIndex to regular columns
                tel_data = tel_data.reset_index(drop=True).copy()

                # Get lap_id from the map
                lap_id = lap_id_map.get((driver_number_int, lap_number))
                if not lap_id:
                    logger.debug(f"No lap_id found for driver {drv}, lap {lap_number}")

                tel_data["driver_session_id"] = driver_session_id
                tel_data["lap_id"] = lap_id  # Can be None if not found in map

                # Vectorized conversion and sanitization
                tel_data = tel_data.assign(
                    # Convert "Date" (which can be NaT, null, or "nan") to ISO strings
                    date_iso=lambda df: pd.to_datetime(df["Date"], errors="coerce").dt.strftime("%Y-%m-%dT%H:%M:%S"),
                    # Convert times in numeric columns; invalid values become NaN
                    session_time_ms=lambda df: df["SessionTime"].dt.total_seconds() * 1000,
                    time_ms=lambda df: df["Time"].dt.total_seconds() * 1000,
                    # Sanitize "Source" column: if null, "nan", or empty then set to None
                    source_sanitized=lambda df: df["Source"].mask(
                        df["Source"].isnull() | (df["Source"] == "nan") | (df["Source"] == ""), None
                    ),
                    # Other string fields – default to empty string if NaN
                    driver_ahead_str=lambda df: df["DriverAhead"].fillna("").astype(str),
                    status_str=lambda df: df["Status"].fillna("").astype(str),
                    # Numeric conversions – invalid values become NaN
                    distance_to_driver_ahead_float=lambda df: pd.to_numeric(
                        df["DistanceToDriverAhead"], errors="coerce"
                    ),
                    distance_float=lambda df: pd.to_numeric(df["Distance"], errors="coerce"),
                    relative_distance_float=lambda df: pd.to_numeric(df["RelativeDistance"], errors="coerce"),
                    x_float=lambda df: pd.to_numeric(df["X"], errors="coerce"),
                    y_float=lambda df: pd.to_numeric(df["Y"], errors="coerce"),
                    z_float=lambda df: pd.to_numeric(df["Z"], errors="coerce"),
                    speed_float=lambda df: pd.to_numeric(df["Speed"], errors="coerce"),
                    drs_int=lambda df: pd.to_numeric(df["DRS"], errors="coerce", downcast="integer"),
                    # Round the RPM value before converting to a nullable integer
                    rpm_int=lambda df: pd.to_numeric(df["RPM"], errors="coerce").round().astype("Int64"),
                    gear_int=lambda df: pd.to_numeric(df["nGear"], errors="coerce", downcast="integer"),
                    throttle_float=lambda df: pd.to_numeric(df["Throttle"], errors="coerce"),
                    # Convert Brake to boolean
                    brake_bool=lambda df: df["Brake"].astype(bool),
                )

                # Assemble final dataframe with column names matching the Telemetry model
                df_final = pd.DataFrame(
                    {
                        "date": tel_data["date_iso"],
                        "session_time": tel_data["session_time_ms"],
                        "time": tel_data["time_ms"],
                        "source": tel_data["source_sanitized"],
                        "driver_ahead": tel_data["driver_ahead_str"],
                        "distance_to_driver_ahead": tel_data["distance_to_driver_ahead_float"],
                        "distance": tel_data["distance_float"],
                        "relative_distance": tel_data["relative_distance_float"],
                        "x": tel_data["x_float"],
                        "y": tel_data["y_float"],
                        "z": tel_data["z_float"],
                        "status": tel_data["status_str"],
                        "speed": tel_data["speed_float"],
                        "drs": tel_data["drs_int"],
                        "rpm": tel_data["rpm_int"],
                        "gear": tel_data["gear_int"],
                        "throttle": tel_data["throttle_float"],
                        "brake": tel_data["brake_bool"],
                        "driver_session_id": tel_data["driver_session_id"],
                        "lap_id": tel_data["lap_id"],
                    }
                )

                telemetry_records.extend(df_final.to_dict(orient="records"))
                total_rows += len(df_final)

                # Batch insert when we reach the threshold
                if len(telemetry_records) >= TELEMETRY_DATA_UPLOAD_BATCH_SIZE:
                    bulk_insert_telemetry_data(telemetry_records)
                    logger.debug(f"{len(telemetry_records)} rows inserted (batch).")
                    telemetry_records = []

            except KeyError as e:
                logger.warning(f"KeyError for driver {drv}, lap {lap_number}: {e}")
                continue
            except AttributeError as e:
                logger.warning(f"AttributeError for driver {drv}, lap {lap_number}: {e}")
                continue
            except Exception as e:
                logger.warning(f"Unexpected error for driver {drv}, lap {lap_number}: {type(e).__name__}: {e}")
                continue

    # Insert remaining records
    if telemetry_records:
        bulk_insert_telemetry_data(telemetry_records)
        logger.debug(f"{len(telemetry_records)} rows inserted (final batch).")

    if total_rows == 0:
        logger.warning("No telemetry data inserted.")
        return

    logger.info("Telemetry data insert successful.")
    time_taken = time.time() - start_time
    logger.info(f"Telemetry data inserted ({total_rows} rows) in {format_duration_dhms(time_taken)}")


__all__ = ["insert_telemetry_data_binning", "insert_telemetry_data_per_lap"]
