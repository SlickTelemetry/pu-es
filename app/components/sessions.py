import reflex as rx

from app.state import AppState


def sessions_section() -> rx.Component:
    return rx.vstack(
        rx.heading("Sessions", size="4"),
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
            rx.select(
                [str(i) for i in range(1, 25)],
                placeholder="Weekend",
            ),
            rx.input(placeholder="Sessions (e.g., 1,3,4, ...)"),
        ),
    )
