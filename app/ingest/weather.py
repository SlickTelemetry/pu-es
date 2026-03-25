from __future__ import annotations

import uuid

import fastf1.core
from loguru import logger

from app.models import Weather
from app.utils.constants import WEATHER_TABLE
from app.utils.utils import convert_to_milliseconds, insert_into_table


def insert_weather_data(session: fastf1.core.Session, session_id: str):
    """
    Insert weather data into the database.

    Args:
    - session: The session object containing weather data.
    - session_id: The ID of the session.
    """

    weather = session.weather_data
    if weather.empty:
        logger.error("No weather data available.")

        return
    weather = weather.reset_index(drop=True)

    weather_data_list = []
    for _, row in weather.iterrows():
        weather_data_id = str(uuid.uuid4())
        weather_data = Weather(
            id=weather_data_id,
            session_time=convert_to_milliseconds(row["Time"]),
            humidity=float(row["Humidity"]),
            track_temperature=float(row["TrackTemp"]),
            air_temperature=float(row["AirTemp"]),
            pressure=float(row["Pressure"]),
            rainfall=bool(row["Rainfall"]),
            wind_direction=int(row["WindDirection"]),
            wind_speed=float(row["WindSpeed"]),
            session_id=session_id,
        )
        weather_data_list.append(weather_data.model_dump())

    # bulk insert
    logger.info("Inserting weather data ...")
    try:
        insert_into_table(WEATHER_TABLE, weather_data_list)
    except Exception as e:
        logger.error(f"Error inserting weather data: {e}")
        return
    logger.info("Weather data insert successful.")


__all__ = ["insert_weather_data"]
