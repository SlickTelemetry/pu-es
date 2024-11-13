import reflex as rx

from app.components.start_operation_button import start_operation_button
from app.state import AppState


def seasons_section() -> rx.Component:
    operation_name = "Seasons"
    return rx.vstack(
        rx.hstack(
            rx.heading("Seasons", size="4"),
            rx.tooltip(
                rx.icon("triangle-alert", color="orange"),
                content="Long running operation!",
            ),
        ),
        rx.hstack(
            start_operation_button(operation_name),
            rx.input(
                placeholder="Years (e.g., 2020,2023, ...)",
                disabled=AppState.is_running,
            ),
        ),
    )
