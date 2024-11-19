import logging

# Configure the logger
logger = logging.getLogger("app_logger")
logger.setLevel(logging.INFO)

# Create a console handler and set the level to info
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)

# Create a formatter and set it for the handler
formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
console_handler.setFormatter(formatter)

# Add the handler to the logger
logger.addHandler(console_handler)
