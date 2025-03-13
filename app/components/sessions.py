import reflex as rx

from app.components.custom_inputs import sessions_input
from app.components.start_operation_button import start_operation_button
from app.state import AppState, SessionsWeekendSelectState, SessionsYearSelectState
from app.utils.constants import MAX_GPS, MAX_YEAR, MIN_GPS, MIN_YEAR


def sessions_section() -> rx.Component:
    operation_name = "Sessions"

    return rx.vstack(
        rx.heading("Sessions", size="4"),
        rx.hstack(
            start_operation_button(operation_name),
            rx.select(
                [str(i) for i in range(MAX_YEAR, MIN_YEAR - 1, -1)],
                placeholder="Year",
                disabled=AppState.is_running,
                default_value=str(MAX_YEAR),
                on_change=SessionsYearSelectState.on_change,
            ),
            rx.select(
                [str(i) for i in range(MAX_GPS, MIN_GPS - 1, -1)],
                placeholder="Weekend",
                disabled=AppState.is_running,
                default_value=str(MIN_GPS),
                on_change=SessionsWeekendSelectState.on_change,
            ),
            sessions_input(),
        ),
        rx.hstack(
            rx.text("cache_only (-c)"),
            rx.checkbox(disabled=AppState.is_running, on_change=AppState.set_sessions_cache_only_enabled),  # type: ignore[attr-defined]
            rx.text("force_update (-f)"),
            rx.checkbox(disabled=AppState.is_running, on_change=AppState.set_sessions_force_update_enabled),  # type: ignore[attr-defined]
            rx.text("drop_telemetry_indexes (-d)"),
            rx.checkbox(disabled=AppState.is_running, on_change=AppState.set_sessions_drop_telemetry_indexes_enabled),  # type: ignore[attr-defined]
        ),
    )
