import reflex as rx

from app.state import AppState, SeasonsInputState, SessionsInputState, WeekendsInputState


def sessions_input() -> rx.Component:
    return rx.cond(
        SessionsInputState.is_input_error,
        rx.input(
            placeholder="Sessions (e.g., 1,3,4, ...)",
            disabled=AppState.is_running,
            on_blur=SessionsInputState.on_blur,
            variant="soft",
            color_scheme="red",
        ),
        rx.input(
            placeholder="Sessions (e.g., 1,3,4, ...)",
            disabled=AppState.is_running,
            on_blur=SessionsInputState.on_blur,
        ),
    )


def weekends_input() -> rx.Component:
    return rx.cond(
        WeekendsInputState.is_input_error,
        rx.input(
            placeholder="Weekends (e.g., 1,14,20, ...)",
            disabled=AppState.is_running,
            on_blur=WeekendsInputState.on_blur,
            variant="soft",
            color_scheme="red",
        ),
        rx.input(
            placeholder="Weekends (e.g., 1,14,20, ...)",
            disabled=AppState.is_running,
            on_blur=WeekendsInputState.on_blur,
        ),
    )


def seasons_input() -> rx.Component:
    return rx.cond(
        SeasonsInputState.is_input_error,
        rx.input(
            placeholder="Years (e.g., 2020,2023, ...)",
            disabled=AppState.is_running,
            on_blur=SeasonsInputState.on_blur,
            variant="soft",
            color_scheme="red",
        ),
        rx.input(
            placeholder="Years (e.g., 2020,2023, ...)",
            disabled=AppState.is_running,
            on_blur=SeasonsInputState.on_blur,
        ),
    )
