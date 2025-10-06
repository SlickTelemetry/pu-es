import logging
import sys
from typing import Literal, Union

from logtail import LogtailHandler
from loguru import logger

from app.utils.constants import BETTERSTACK_INGEST_HOST, BETTERSTACK_SOURCE_TOKEN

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

    # Better Stack integration (only for prod and safe: will never crash the app)
    try:
        if BETTERSTACK_SOURCE_TOKEN and BETTERSTACK_INGEST_HOST:
            logtail_logger = logging.getLogger("betterstack")
            logtail_logger.setLevel(logging.NOTSET)  # don't filter here; let Loguru decide
            logtail_logger.propagate = False
            if not any(isinstance(h, LogtailHandler) for h in logtail_logger.handlers):
                logtail_logger.addHandler(
                    LogtailHandler(
                        source_token=BETTERSTACK_SOURCE_TOKEN,
                        host=BETTERSTACK_INGEST_HOST,
                    )
                )

            def _loguru_to_stdlib_sink(message):
                try:
                    rec = message.record
                    lr = logtail_logger.makeRecord(
                        name=rec["name"],
                        level=rec["level"].no,
                        fn=rec["file"].path,
                        lno=rec["line"],
                        msg=rec["message"],
                        args=(),
                        exc_info=rec["exception"],
                    )
                    logtail_logger.handle(lr)
                except Exception:
                    logger.warning("Failed to handle log entry in Better Stack Logtail sink")
                    pass

            # Use the same level passed to configure_logging
            logger.add(_loguru_to_stdlib_sink, level=level)
            logger.info("Better Stack Logtail sink enabled")
    except Exception as e:
        logger.warning(f"Better Stack Logtail setup failed; continuing without remote sink: {e}")


def get_logger():
    """
    Get the configured loguru logger instance.

    Returns:
    - The configured loguru logger
    """

    return logger
