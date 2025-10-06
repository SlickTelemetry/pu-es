import logging
import sys
from typing import Literal, Union

from loguru import logger

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

# Remove default loguru handler
logger.remove(0)


def configure_logging(level: Union[LogLevel, str] = "INFO") -> None:
    """
    Configure application-wide logging with the specified log level.

    Args:
    - level: The log level to use (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """

    # Reset existing sinks so reconfiguring doesn't duplicate output
    logger.remove()

    # Convert string level to uppercase and validate
    loguru_level = level.upper()

    # Validate the level
    if loguru_level not in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
        raise ValueError(f"Invalid log level: {level}. Must be one of: DEBUG, INFO, WARNING, ERROR, CRITICAL")

    # Add stderr handler with the specified level and preserve original loguru formatting
    # This format includes colors, source file info, and line numbers like the original
    logger.add(
        sys.stderr,
        level=loguru_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
        "<level>{message}</level>",
        colorize=True,
    )

    # Also configure FastF1 logging to be less verbose
    fastf1_logger = logging.getLogger("fastf1")
    fastf1_logger.setLevel(logging.ERROR)

    # Log the configuration
    logger.info(f"Logging level: {loguru_level}")


def get_logger():
    """
    Get the configured loguru logger instance.

    Returns:
    - The configured loguru logger
    """

    return logger
