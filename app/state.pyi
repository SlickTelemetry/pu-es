import reflex as rx

class AppState(rx.State):
    is_running: bool
    current_operation: str
    logs: str

    sessions_cache_only_enabled: bool
    sessions_force_update_enabled: bool
    sessions_drop_telemetry_indexes_enabled: bool

    weekends_cache_only_enabled: bool
    weekends_force_update_enabled: bool
    weekends_drop_telemetry_indexes_enabled: bool

    seasons_cache_only_enabled: bool
    seasons_force_update_enabled: bool
    seasons_drop_telemetry_indexes_enabled: bool

    def __init__(self, *args, **kwargs) -> None: ...
    async def run_operation_from_gui(self, operation_name: str): ...
    def start_operation(self, operation_name: str) -> rx.Component: ...
    def finish_operation(self) -> None: ...
    def clear_logs(self) -> None: ...

class SessionsInputState(rx.State):
    text: str
    is_input_error: bool

    async def on_blur(self, text: str) -> None: ...

class SessionsYearSelectState(rx.State):
    selected_year: int

    async def on_change(self, selected_year: str) -> None: ...

class SessionsWeekendSelectState(rx.State):
    selected_weekend: int

    async def on_change(self, selected_weekend: str) -> None: ...

class WeekendsInputState(rx.State):
    text: str
    is_input_error: bool

    async def on_blur(self, text: str) -> None: ...

class WeekendsYearSelectState(rx.State):
    selected_year: int

    async def on_change(self, selected_year: str) -> None: ...

class SeasonsInputState(rx.State):
    text: str
    is_input_error: bool

    async def on_blur(self, text: str) -> None: ...
