import reflex as rx

from app.components.start_operation_button import start_operation_button
from app.state import AppState


def sessions_section() -> rx.Component:
    operation_name = "Sessions"
    return rx.vstack(
        rx.heading("Sessions", size="4"),
        rx.hstack(
            start_operation_button(operation_name),
            rx.select(
                [str(i) for i in range(2018, 2025)],
                placeholder="Year",
                disabled=AppState.is_running,
            ),
            rx.select(
                [str(i) for i in range(1, 25)],
                placeholder="Weekend",
                disabled=AppState.is_running,
            ),
            rx.input(
                placeholder="Sessions (e.g., 1,3,4, ...)",
                disabled=AppState.is_running,
            ),
        ),
    )
