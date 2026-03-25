from __future__ import annotations

import fastf1.core
import pandas as pd


def _filter_session_results(session: fastf1.core.Session, results: pd.DataFrame) -> pd.DataFrame:
    """
    Filter session results to exclude problematic driver entries based on known issues.

    Args:
    - session: The session object containing event and session information.
    - results: The results DataFrame to filter.

    Returns:
    - filtered_results: The filtered DataFrame with problematic entries removed.
    """

    filtered_results = results.copy()

    # https://slicktelemetry.atlassian.net/browse/PUES-41
    # Filter out drivers having "None None" as their full name from year 2023 gp 11 session 1
    if session.event.EventDate.year == 2023 and session.event.RoundNumber == 11 and session.name == "Practice 1":
        filtered_results = filtered_results[filtered_results["FullName"] != "None None"]

    # https://slicktelemetry.atlassian.net/browse/PUES-41
    # Filter out Sergio Perez from year 2020 gp 4 session 1 using his full name
    if session.event.EventDate.year == 2020 and session.event.RoundNumber == 4 and session.name == "Practice 1":
        filtered_results = filtered_results[filtered_results["FullName"] != "Sergio Perez"]

    # https://slicktelemetry.atlassian.net/browse/PUES-37
    # Filter out drivers having "None None" as their full name from year 2025 gp 16 session 1
    if session.event.EventDate.year == 2025 and session.event.RoundNumber == 16 and session.name == "Practice 1":
        filtered_results = filtered_results[filtered_results["FullName"] != "None None"]

    return filtered_results


def _should_exclude_lap1(session: fastf1.core.Session) -> bool:
    """
    Exclude lap 1 from laps + telemetry for specific known-bad data.
    https://slicktelemetry.atlassian.net/browse/PUES-7

    Currently:
    - Race session
    - season/year 2024
    - event/round 8
    """

    return session.name == "Race" and int(session.event.EventDate.year) == 2024 and int(session.event.RoundNumber) == 8


__all__ = ["_filter_session_results", "_should_exclude_lap1"]
