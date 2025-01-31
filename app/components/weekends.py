import reflex as rx

from app.components.custom_inputs import weekends_input
from app.components.start_operation_button import start_operation_button
from app.state import AppState, WeekendsYearSelectState
from app.utils.constants import MAX_YEAR


def weekends_section() -> rx.Component:
    operation_name = "Weekends"

    return rx.vstack(
        rx.hstack(
            rx.heading("Weekends", size="4"),
            rx.tooltip(
                rx.icon("triangle-alert", color="orange"),
                content="Long running operation!",
            ),
        ),
        rx.hstack(
            start_operation_button(operation_name),
            rx.select(
                [str(i) for i in range(2024, 2017, -1)],
                placeholder="Year",
                disabled=AppState.is_running,
                default_value=str(MAX_YEAR),
                on_change=WeekendsYearSelectState.on_change,
            ),
            weekends_input(),
        ),
        rx.hstack(
            rx.text("cache_only (-c)"),
            rx.checkbox(disabled=AppState.is_running, on_change=AppState.set_weekends_cache_only_enabled),
            rx.text("force_update (-f)"),
            rx.checkbox(disabled=AppState.is_running, on_change=AppState.set_weekends_force_update_enabled),
            rx.text("drop_telemetry_indexes (-d)"),
            rx.checkbox(disabled=AppState.is_running, on_change=AppState.set_weekends_drop_telemetry_indexes_enabled),
        ),
    )
