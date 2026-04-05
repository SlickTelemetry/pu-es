from __future__ import annotations

import time

from loguru import logger

from app.utils.db_clients import DatabaseConnection
from app.utils.utils import format_duration_dhms


def delete_telemetry_data_for_year(year: int) -> bool:
    """
    Deletes all telemetry data for a given year.
    """

    conn = DatabaseConnection.get_connection()
    if conn is None:
        logger.error("Database connection not available.")
        return False

    logger.info(f"Deleting telemetry data for year {year} ...")
    deletion_start_time = time.time()
    try:
        with conn.cursor() as cursor:
            # Delete in chunks (per session) to avoid one massive transaction for a full year.
            cursor.execute(
                """
                SELECT s.id
                FROM sessions s
                JOIN events e ON s.event_id = e.id
                WHERE e.year = %s
                ORDER BY s.id
                """,
                (year,),
            )
            session_ids = [row[0] for row in cursor.fetchall()]

            if not session_ids:
                logger.warning(f"No data found for year {year}.")
                return False

            total_deleted = 0
            logger.warning(f"Deleting telemetry for {len(session_ids)} sessions in year {year}...")

            for idx, session_id in enumerate(session_ids, start=1):
                session_delete_start_time = time.time()
                logger.warning(f"[{idx}/{len(session_ids)}] Deleting telemetry for session {session_id}...")
                cursor.execute(
                    """
                    DELETE FROM telemetry t
                    USING driver_sessions ds
                    WHERE t.driver_session_id = ds.id
                      AND ds.session_id = %s
                    """,
                    (session_id,),
                )
                deleted = cursor.rowcount
                total_deleted += deleted
                conn.commit()
                session_delete_duration = time.time() - session_delete_start_time
                logger.warning(
                    f"[{idx}/{len(session_ids)}] Deleted {deleted} telemetry rows for session {session_id}. "
                    f"Duration: {format_duration_dhms(session_delete_duration)}."
                )

            total_duration = time.time() - deletion_start_time
            logger.info(
                f"Successfully deleted {total_deleted} telemetry rows for year {year}. "
                f"Total duration: {format_duration_dhms(total_duration)}."
            )
            return True
    except Exception as e:
        total_duration = time.time() - deletion_start_time
        if conn is not None:
            conn.rollback()
        logger.error(
            f"Error deleting telemetry data for year {year} after {format_duration_dhms(total_duration)}. Error: {e}"
        )
        return False


__all__ = ["delete_telemetry_data_for_year"]
