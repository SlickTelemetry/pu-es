import reflex as rx


class AppState(rx.State):
    is_running: bool = False
    logs: str = ""

    @rx.event
    def start_operation(self):
        self.logs += "Operation started.\n"

    @rx.event
    def clear_logs(self):
        self.logs = ""
