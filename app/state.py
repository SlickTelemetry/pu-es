import reflex as rx


class AppState(rx.State):
    is_running: bool = False
    current_operation: str = ""
    logs: str = ""

    @rx.event
    def start_operation(self, operation_name: str):
        self.is_running = True
        self.current_operation = operation_name
        self.logs += f"{operation_name} Operation started.\n"

        for i in range(1, 10_000):
            yield
        self.finish_operation()

    @rx.event
    def finish_operation(self):
        self.is_running = False
        self.current_operation = ""
        self.logs += "Operation completed.\n"

    @rx.event
    def clear_logs(self):
        self.logs = ""
