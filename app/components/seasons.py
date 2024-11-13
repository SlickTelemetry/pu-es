import reflex as rx

from app.state import AppState


def seasons_section() -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.heading("Seasons", size="4"),
            rx.tooltip(
                rx.icon("triangle-alert", color="orange"),
                content="Long running operation!",
            ),
        ),
        rx.hstack(
            rx.button(
                "Start Operation",
                disabled=AppState.is_running,
                on_click=AppState.start_operation,
            ),
            rx.input(placeholder="Years (e.g., 2020,2023, ...)"),
        ),
    )
