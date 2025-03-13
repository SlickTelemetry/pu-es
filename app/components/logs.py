import reflex as rx

from app.state import AppState


def logs_section() -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.heading("Logs", size="4"),
            rx.button(
                rx.icon("trash", size=18),  # type: ignore[operator]
                size="1",
                color_scheme="red",
                on_click=AppState.clear_logs,
                disabled=rx.cond((AppState.logs == "") | AppState.is_running, True, False),
            ),
        ),
        rx.text_area(
            value=AppState.logs,
            read_only=True,
            rows="10",
            width="100%",
        ),
        width="100%",
    )
