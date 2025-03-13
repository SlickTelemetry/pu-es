import reflex as rx

from app.state import AppState


def start_operation_button(operation_name: str):
    return rx.button(
        f"Ingest {operation_name}",
        disabled=AppState.is_running | (AppState.current_operation == operation_name),
        loading=AppState.current_operation == operation_name,
        on_click=lambda: AppState.start_operation(operation_name),  # type: ignore[call-arg, arg-type]
    )


def start_operation_button_danger(operation_name: str):
    return rx.button(
        operation_name,
        color_scheme="red",
        disabled=AppState.is_running | (AppState.current_operation == operation_name),
        loading=AppState.current_operation == operation_name,
        on_click=lambda: AppState.start_operation(operation_name),  # type: ignore[call-arg, arg-type]
    )
