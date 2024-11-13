import reflex as rx

from app.state import AppState


def start_operation_button(operation_name: str):
    return rx.button(
        "Start Operation",
        loading=AppState.current_operation == operation_name,
        disabled=AppState.is_running & (AppState.current_operation != operation_name),
        on_click=lambda: AppState.start_operation(operation_name),
    )
