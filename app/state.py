import reflex as rx

from app.utils.constants import MAX_GPS, MAX_SESSIONS, MAX_YEAR, MIN_GPS, MIN_SESSIONS, MIN_YEAR


class AppState(rx.State):
    is_running: bool = False
    current_operation: str = ""
    logs: str = ""

    @rx.event(background=True)
    async def run_operation_from_gui(self, operation_name: str):
        """
        Run the operation selected in the GUI.
        """

        for _ in range(1, 10_000):
            yield

        async with self:
            self.finish_operation()

    @rx.event
    def start_operation(self, operation_name: str):
        self.is_running = True
        self.current_operation = operation_name
        self.logs += f"{self.current_operation} Operation started.\n"
        return AppState.run_operation_from_gui(operation_name)

    @rx.event
    def finish_operation(self):
        self.is_running = False
        self.logs += f"{self.current_operation} Operation completed.\n"
        self.current_operation = ""

    @rx.event
    def clear_logs(self):
        self.logs = ""


class SessionsInputState(rx.State):
    text: str = ""
    is_input_error: bool = False

    @rx.event
    async def on_blur(self, text: str):
        self.text = text
        self.is_input_error = False

        if not text:
            return
        try:
            sessions = [int(i) for i in text.split(",")]
            if not all(MIN_SESSIONS <= i <= MAX_SESSIONS for i in sessions):
                raise ValueError
            self.text = ",".join(map(str, sorted(set(sessions))))
        except ValueError:
            yield rx.toast.error(f"Invalid input. Valid range: [{MIN_SESSIONS} - {MAX_SESSIONS}]")
            self.text = ""
            self.is_input_error = True


class WeekendsInputState(rx.State):
    text: str = ""
    is_input_error: bool = False

    @rx.event
    async def on_blur(self, text: str):
        self.text = text
        self.is_input_error = False

        if not text:
            return
        try:
            weekends = [int(i) for i in text.split(",")]
            if not all(MIN_GPS <= i <= MAX_GPS for i in weekends):
                raise ValueError
            self.text = ",".join(map(str, sorted(set(weekends))))
        except ValueError:
            yield rx.toast.error(f"Invalid input. Valid range: [{MIN_GPS} - {MAX_GPS}]")
            self.text = ""
            self.is_input_error = True


class SeasonsInputState(rx.State):
    text: str = ""
    is_input_error: bool = False

    @rx.event
    async def on_blur(self, text: str):
        self.text = text
        self.is_input_error = False

        if not text:
            return
        try:
            seasons = [int(i) for i in text.split(",")]
            if not all(MIN_YEAR <= i <= MAX_YEAR for i in seasons):
                raise ValueError
            self.text = ",".join(map(str, sorted(set(seasons))))
        except ValueError:
            yield rx.toast.error("Invalid input. Valid range: [{MIN_YEAR} - {MAX_YEAR}]")
            self.text = ""
            self.is_input_error = True
