# Built-in
import logging


class WebSocketLoggingHandler(logging.Handler):
    def __init__(self, send_log_func):
        super().__init__()
        self.send_log_func = send_log_func
        # Set the formatter for this handler to include the log level
        formatter = logging.Formatter("%(levelname)s: %(message)s")
        self.setFormatter(formatter)

    def emit(self, record):
        # Format the record using the handler's formatter
        log_entry = self.format(record)
        # Send the formatted log message
        self.send_log_func(log_entry)


# Configure the logger
logger = logging.getLogger("app_logger")
logger.setLevel(logging.INFO)
