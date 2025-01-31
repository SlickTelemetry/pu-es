import reflex as rx

from app.components.custom_inputs import seasons_input
from app.components.start_operation_button import start_operation_button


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
        rx.hstack(start_operation_button(operation_name), seasons_input()),
    )
