"""
Ingestion helpers split by table/module.

This package intentionally has a small public surface; callers should
import from :mod:`app.utils.ingest_helpers` (facade).
"""

from __future__ import annotations

# Facade module.
# Kept to preserve the existing import surface:
# `app.main`, `app.cli`, and `app.gui` import ingestion helpers from here.
from .circuits import insert_circuit_data
from .constructors import insert_constructors
from .deletion import delete_telemetry_data_for_year
from .driver_sessions import insert_drivers_and_sessions, update_driver_sessions_with_constructor
from .events import insert_event_data
from .laps import insert_laps_data
from .race_control import insert_race_control_messages
from .results import insert_results
from .schedule import insert_event_schedule
from .sessions import insert_session_data, load_session_data
from .standings import insert_standings
from .telemetry import insert_telemetry_data_binning, insert_telemetry_data_per_lap
from .track_status import insert_track_status
from .weather import insert_weather_data

__all__ = [
    "delete_telemetry_data_for_year",
    "insert_circuit_data",
    "insert_constructors",
    "insert_drivers_and_sessions",
    "insert_event_data",
    "insert_event_schedule",
    "insert_laps_data",
    "insert_race_control_messages",
    "insert_results",
    "insert_session_data",
    "insert_standings",
    "insert_telemetry_data_binning",
    "insert_telemetry_data_per_lap",
    "insert_track_status",
    "insert_weather_data",
    "load_session_data",
    "update_driver_sessions_with_constructor",
]
