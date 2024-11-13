import reflex as rx

from app.state import AppState


def weekends_section() -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.heading("Weekends", size="4"),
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
            rx.select(
                [str(i) for i in range(2018, 2025)],
                placeholder="Year",
            ),
            rx.input(placeholder="Weekends (e.g., 1,14,20, ...)"),
        ),
    )
