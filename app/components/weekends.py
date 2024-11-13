import reflex as rx

from app.components.custom_inputs import weekends_input
from app.components.start_operation_button import start_operation_button
from app.state import AppState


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
                [str(i) for i in range(2018, 2025)],
                placeholder="Year",
                disabled=AppState.is_running,
            ),
            weekends_input(),
        ),
    )
