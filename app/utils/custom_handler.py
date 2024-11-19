import logging


class ReflexLogHandler(logging.Handler):
    def __init__(self, app_state):
        super().__init__()
        self.app_state = app_state

    def emit(self, record):
        log_entry = self.format(record)
        self.app_state.logs += f"{log_entry}\n"
