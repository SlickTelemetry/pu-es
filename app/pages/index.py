import reflex as rx

from app import __version__
from app.components.custom_inputs import seasons_input
from app.components.logs import logs_section
from app.components.seasons import seasons_section
from app.components.sessions import sessions_section
from app.components.start_operation_button import start_operation_button, start_operation_button_danger
from app.components.weekends import weekends_section


@rx.page(
    route="/",
    title="Slickery & Chicanery!",
    description="SlickTelemetry data ingestion tool.",
)
def index() -> rx.Component:
    return rx.container(
        rx.color_mode.button(position="top-right"),  # type: ignore[attr-defined]
        rx.vstack(
            rx.heading("Slickery & Chicanery!", size="8"),
            rx.text(f"🏎️ SlickTelemetry data ingestion tool v{__version__} 🏎️"),
            sessions_section(),
            rx.divider(),
            weekends_section(),
            rx.divider(),
            seasons_section(),
            rx.divider(),
            rx.hstack(start_operation_button("event-schedule"), seasons_input()),
            rx.divider(),
            rx.callout(
                "Destructive Operations!",
                icon="triangle_alert",
                color_scheme="red",
                role="alert",
            ),
            rx.hstack(
                start_operation_button_danger("db-clean"),
                start_operation_button_danger("db-prepare"),
                start_operation_button_danger("drop-telemetry-indexes"),
                start_operation_button_danger("create-telemetry-indexes"),
            ),
            rx.hstack(
                start_operation_button_danger("clear-fastf1-cache"),
                start_operation_button_danger("setup-hasura"),
            ),
            rx.divider(),
            logs_section(),
            align="center",
        ),
    )
