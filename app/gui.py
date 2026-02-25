import asyncio
import logging
import re
from dataclasses import dataclass
from typing import Literal

import sentry_sdk
from loguru import logger
from nicegui import app, binding, ui

from app import __version__
from app.main import main as app_main
from app.utils.constants import (
    DB_SIZE_COUNT_DOWN_SECONDS,
    DEFAULT_LOG_LEVEL,
    FIA_DOCS_POLL_INTERVAL,
    MAX_GPS,
    MAX_SESSIONS,
    MAX_YEAR,
    MIN_GPS,
    MIN_SESSIONS,
    MIN_YEAR,
    VALID_LOG_LEVELS,
)
from app.utils.fia_docs.main import (
    download_fia_documents,
    ingest_fia_documents_to_db,
    poll_latest_fia_documents,
    scrape_fia_documents,
)
from app.utils.ingest_helpers import insert_event_schedule
from app.utils.logging_config import configure_logging
from app.utils.utils import show_confirmation_dialog

# Store logs in a list for download
log_storage = []

# Store the polling task for cancellation
fia_polling_task = None
fia_polling_active = False


@dataclass
class Counter:
    """
    A counter class that can be used to store a value and increment it.
    """

    value: int = 0


countdown = Counter()


class LoguruHandler(logging.Handler):
    """
    A class that can be used to store the loguru handler.
    """

    def __init__(self):
        """
        Initializes the loguru handler.
        """

        super().__init__()
        self.log_elements: list[ui.log] = []
        self.level_styles = {
            logging.DEBUG: "text-grey",
            logging.INFO: "text-blue",
            logging.WARNING: "text-orange",
            logging.ERROR: "text-red",
            logging.CRITICAL: "text-purple",
        }

    def emit(self, record):
        """
        Emits the log entry.
        """
        try:
            log_entry = self.format(record)
            classes = self.level_styles.get(record.levelno, "")
            for log_element in self.log_elements[:]:
                try:
                    log_element.push(log_entry, classes=classes)
                except RuntimeError as e:
                    if "client this element belongs to has been deleted" in str(e):
                        self.log_elements.remove(log_element)
                    else:
                        sentry_sdk.capture_exception(e)
                        raise
            log_storage.append(log_entry)
            download_logs_button.set_enabled(True)
            clear_logs_button.set_enabled(True)
        except Exception as e:
            sentry_sdk.capture_exception(e)
            self.handleError(record)


loguru_handler = LoguruHandler()


@binding.bindable_dataclass
class Sessions:
    """
    A class that can be used to store the sessions configuration.
    """

    selected_year: int = MAX_YEAR
    selected_weekend: int = MAX_GPS
    cache_only: bool = False
    no_cache: bool = False
    force_update_database: bool = False
    force_update_fastf1_cache: bool = False
    drop_telemetry_indexes: bool = False
    use_telemetry_binning: bool = False
    skip_telemetry_ingestion: bool = False


sessions_obj = Sessions()


@binding.bindable_dataclass
class Weekends:
    """
    A class that can be used to store the weekends configuration.
    """

    selected_year: int = MAX_YEAR
    cache_only: bool = False
    no_cache: bool = False
    force_update_database: bool = False
    force_update_fastf1_cache: bool = False
    drop_telemetry_indexes: bool = False
    use_telemetry_binning: bool = False
    skip_telemetry_ingestion: bool = False


weekends_obj = Weekends()


@binding.bindable_dataclass
class Seasons:
    """
    A class that can be used to store the seasons configuration.
    """

    cache_only: bool = False
    no_cache: bool = False
    force_update_database: bool = False
    force_update_fastf1_cache: bool = False
    drop_telemetry_indexes: bool = False
    use_telemetry_binning: bool = False
    skip_telemetry_ingestion: bool = False


seasons_obj = Seasons()


@binding.bindable_dataclass
class LoggingConfig:
    """
    A class that can be used to store the logging configuration.
    """

    log_level: str = DEFAULT_LOG_LEVEL


logging_config = LoggingConfig()


@binding.bindable_dataclass
class FiaDocs:
    """
    A class that can be used to store the FIA docs configuration.
    """

    selected_year: int = MAX_YEAR


fia_docs_obj = FiaDocs()


@binding.bindable_dataclass
class FiaPolling:
    """
    A class that can be used to store the FIA polling configuration.
    """

    ingest_to_db: bool = True


fia_polling_obj = FiaPolling()


class AppState:
    """
    A class to hold the application state, including the loguru handler ID.
    """

    loguru_handler_id: int | None = None


app_state = AppState()


def update_log_level(*_):
    """
    Updates the log level.
    """

    # Reconfigure global logging and then re-add the GUI sink at the new level
    configure_logging(logging_config.log_level)

    if app_state.loguru_handler_id is not None:
        try:
            logger.remove(app_state.loguru_handler_id)

        except ValueError:
            logger.warning(
                f"Could not remove loguru handler {app_state.loguru_handler_id}. It might have been already removed."
            )

    app_state.loguru_handler_id = logger.add(
        loguru_handler, level=logging_config.log_level, format="{time} | {message}"
    )


def disable_buttons():
    """
    Disables the buttons.
    """

    ingest_sessions_button.set_enabled(False)
    ingest_weekends_button.set_enabled(False)
    ingest_seasons_button.set_enabled(False)
    ingest_event_schedule_button.set_enabled(False)
    custom_jolpica_standings_cache_button.set_enabled(False)
    db_clear_button.set_enabled(False)
    db_prepare_button.set_enabled(False)
    drop_telemetry_indexes_button.set_enabled(False)
    create_telemetry_indexes_button.set_enabled(False)
    clear_fastf1_cache_button.set_enabled(False)
    setup_hasura_button.set_enabled(False)
    export_hasura_metadata_button.set_enabled(False)
    fia_scrape_button.set_enabled(False)
    fia_download_button.set_enabled(False)
    fia_ingest_button.set_enabled(False)
    delete_telemetry_for_year_button.set_enabled(False)
    # Keep polling buttons completely independent - don't disable them


def enable_buttons():
    """
    Enables the buttons.
    """

    ingest_sessions_button.set_enabled(True)
    ingest_weekends_button.set_enabled(True)
    ingest_seasons_button.set_enabled(True)
    ingest_event_schedule_button.set_enabled(True)
    custom_jolpica_standings_cache_button.set_enabled(True)
    db_clear_button.set_enabled(True)
    db_prepare_button.set_enabled(True)
    drop_telemetry_indexes_button.set_enabled(True)
    create_telemetry_indexes_button.set_enabled(True)
    clear_fastf1_cache_button.set_enabled(True)
    setup_hasura_button.set_enabled(True)
    export_hasura_metadata_button.set_enabled(True)
    fia_scrape_button.set_enabled(True)
    fia_download_button.set_enabled(True)
    fia_ingest_button.set_enabled(True)
    delete_telemetry_for_year_button.set_enabled(True)

    # Keep polling buttons completely independent - don't touch them


async def db_clean():
    """
    Cleans the database.
    """

    from app.utils.utils import db_clean

    disable_buttons()

    result = await show_confirmation_dialog(
        message="Clean the database?",
        yes_text="Yes",
        no_text="No",
        yes_color="red",
    )
    if result:
        success = db_clean()
        if success:
            ui.notify("Database clean successful.", type="positive")
        else:
            ui.notify("Failed to clean the database.", type="negative")

    enable_buttons()


async def db_prepare():
    """
    Prepares the database.
    """

    from app.utils.utils import db_prepare

    disable_buttons()

    result = await show_confirmation_dialog(
        message="Prepare the database?",
        yes_text="Yes",
        no_text="No",
        yes_color="red",
    )
    if result:
        success = db_prepare()
        if success:
            ui.notify("Database prepare successful.", type="positive")
        else:
            ui.notify("Failed to prepare the database.", type="negative")

    enable_buttons()


async def delete_telemetry_for_year():
    """
    Deletes telemetry data for a specific year.
    """

    from app.utils.ingest_helpers import delete_telemetry_data_for_year

    if delete_telemetry_for_year_input.validate() and delete_telemetry_for_year_input.value:
        year = int(delete_telemetry_for_year_input.value)

        disable_buttons()
        delete_telemetry_for_year_spinner.set_visibility(True)

        result = await show_confirmation_dialog(
            message=f"Delete all telemetry data for {year}?",
            yes_text="Yes",
            no_text="No",
            yes_color="red",
        )

        if result:
            try:
                success = await asyncio.to_thread(delete_telemetry_data_for_year, year)
                if success:
                    ui.notify(f"Telemetry data for {year} deleted successfully.", type="positive")
                else:
                    ui.notify(f"No telemetry data found for year {year}.", type="warning")
            except Exception as e:
                ui.notify(f"Failed to delete telemetry data: {str(e)}", type="negative")

        enable_buttons()
        delete_telemetry_for_year_spinner.set_visibility(False)


async def setup_hasura():
    """
    Sets up Hasura.
    """

    from app.utils.utils import setup_hasura

    disable_buttons()

    result = await show_confirmation_dialog(
        message="Setup Hasura?",
        yes_text="Yes",
        no_text="No",
        yes_color="red",
    )
    if result:
        success = setup_hasura()
        if success:
            ui.notify("Hasura setup successful.", type="positive")
        else:
            ui.notify("Failed to set up Hasura.", type="negative")

    enable_buttons()


async def export_hasura_metadata():
    """
    Exports the Hasura metadata.
    """

    from app.utils.utils import export_hasura_metadata

    disable_buttons()

    result = await show_confirmation_dialog(
        message="Export Hasura metadata?",
        yes_text="Yes",
        no_text="No",
        yes_color="red",
    )
    if result:
        success = export_hasura_metadata()
        if success:
            ui.notify("Hasura metadata export successful.", type="positive")
        else:
            ui.notify("Failed to export Hasura metadata.", type="negative")

    enable_buttons()


async def custom_jolpica_cache(cache_type: Literal["standings", "laps"]):
    """
    Generates custom Jolpica cache for the given cache type.

    Args:
        cache_type: Type of cache to generate (standings or laps)
    """

    from app.utils.utils import custom_jolpica_cache_laps, custom_jolpica_cache_standings

    all_years = custom_jolpica_all_years_checkbox.value
    if all_years:
        custom_jolpica_spinner.set_visibility(True)
        disable_buttons()

        years = list(range(MIN_YEAR, MAX_YEAR + 1))
        try:
            await asyncio.to_thread(
                custom_jolpica_cache_standings if cache_type == "standings" else custom_jolpica_cache_laps, years, None
            )
            ui.notify(f"Custom Jolpica {cache_type} cache generation successful.", type="positive")
        except Exception as e:
            ui.notify(f"Failed to generate custom Jolpica {cache_type} cache: {str(e)}", type="negative")
    else:
        if custom_jolpica_years.validate() and custom_jolpica_years.value:
            custom_jolpica_spinner.set_visibility(True)
            disable_buttons()

            years = []
            input_value = custom_jolpica_years.value

            if "-" in input_value:
                start_year, end_year = map(int, input_value.split("-"))
                years = list(range(start_year, end_year + 1))
            else:
                years = [int(num) for num in input_value.split(",") if num]

            unique_years = list(set(years))

            # Process rounds if provided and only one year
            rounds = None
            if len(unique_years) == 1 and custom_jolpica_rounds.value:
                if custom_jolpica_rounds.validate():
                    rounds_input = custom_jolpica_rounds.value
                    if "-" in rounds_input:
                        start_round, end_round = map(int, rounds_input.split("-"))
                        rounds = list(range(start_round, end_round + 1))
                    else:
                        rounds = [int(num) for num in rounds_input.split(",") if num]
                    rounds = list(set(rounds))
                else:
                    ui.notify("Invalid rounds format.", type="negative")
                    enable_buttons()
                    custom_jolpica_spinner.set_visibility(False)
                    return

            try:
                await asyncio.to_thread(
                    custom_jolpica_cache_standings if cache_type == "standings" else custom_jolpica_cache_laps,
                    unique_years,
                    rounds,
                )
                ui.notify(f"Custom Jolpica {cache_type} cache generation successful.", type="positive")
            except Exception as e:
                ui.notify(f"Failed to generate custom Jolpica {cache_type} cache: {str(e)}", type="negative")
        else:
            return

    enable_buttons()
    custom_jolpica_spinner.set_visibility(False)


async def drop_telemetry_indexes():
    """
    Drops the telemetry indexes.
    """

    from app.utils.utils import drop_telemetry_indexes

    disable_buttons()

    result = await show_confirmation_dialog(
        message="Drop telemetry indexes?",
        yes_text="Yes",
        no_text="No",
        yes_color="red",
    )
    if result:
        success = drop_telemetry_indexes()
        if success:
            ui.notify("Telemetry indexes drop successful.", type="positive")
        else:
            ui.notify("Failed to drop telemetry indexes.", type="negative")

    enable_buttons()


async def create_telemetry_indexes():
    """
    Creates the telemetry indexes.
    """

    from app.utils.utils import create_telemetry_indexes

    disable_buttons()

    result = await show_confirmation_dialog(
        message="Create telemetry indexes?",
        yes_text="Yes",
        no_text="No",
        yes_color="red",
    )
    if result:
        success = create_telemetry_indexes()
        if success:
            ui.notify("Telemetry indexes create successful.", type="positive")
        else:
            ui.notify("Failed to create telemetry indexes.", type="negative")

    enable_buttons()


async def clear_fastf1_cache():
    """
    Clears the FastF1 cache.
    """

    from app.utils.utils import delete_fastf1_cache

    disable_buttons()

    result = await show_confirmation_dialog(
        message="Clear FastF1 cache?",
        yes_text="Yes",
        no_text="No",
        yes_color="red",
    )
    if result:
        success = delete_fastf1_cache()
        if success:
            ui.notify("FastF1 cache clear successful.", type="positive")
        else:
            ui.notify("Failed to clear FastF1 cache.", type="negative")

    enable_buttons()


async def ingest_event_schedule():
    """
    Ingests the event schedule.
    """

    all_years = all_years_checkbox.value
    if all_years:
        ingest_event_schedule_spinner.set_visibility(True)
        disable_buttons()

        success = await asyncio.to_thread(insert_event_schedule, [], all=True)
    else:
        if event_schedule_years.validate() and event_schedule_years.value:
            ingest_event_schedule_spinner.set_visibility(True)
            disable_buttons()

            years = []
            input_value = event_schedule_years.value

            if "-" in input_value:
                start_year, end_year = map(int, input_value.split("-"))
                years = list(range(start_year, end_year + 1))
            else:
                years = [int(num) for num in input_value.split(",") if num]

            unique_years = list(set(years))
            success = await asyncio.to_thread(insert_event_schedule, unique_years, all=False)
        else:
            return

    if success:
        ui.notify("Ingest event schedule successful.", type="positive")
    else:
        ui.notify("Failed to ingest event schedule.", type="negative")

    enable_buttons()
    ingest_event_schedule_spinner.set_visibility(False)


async def ingest_sessions():
    if sessions_input.validate() and sessions_input.value:
        ingest_sessions_spinner.set_visibility(True)
        disable_buttons()

        sessions = []
        input_value = sessions_input.value

        if "-" in input_value:
            start_session, end_session = map(int, input_value.split("-"))
            sessions = list(range(start_session, end_session + 1))
        else:
            sessions = [int(num) for num in input_value.split(",") if num]

        unique_sessions = list(set(sessions))
        success = await asyncio.to_thread(
            app_main,
            sessions_obj.selected_year,
            sessions_obj.selected_weekend,
            unique_sessions,
            cache_only=sessions_obj.cache_only,
            no_cache=sessions_obj.no_cache,
            force_update_database=sessions_obj.force_update_database,
            force_update_fastf1_cache=sessions_obj.force_update_fastf1_cache,
            drop_telemetry_indexes=sessions_obj.drop_telemetry_indexes,
            use_telemetry_binning=sessions_obj.use_telemetry_binning,
            skip_telemetry_ingestion=sessions_obj.skip_telemetry_ingestion,
        )

        if success:
            ui.notify("Ingest sessions successful.", type="positive")
        else:
            ui.notify("Failed to ingest sessions.", type="negative")

        enable_buttons()
        ingest_sessions_spinner.set_visibility(False)


async def ingest_weekends():
    if weekends_input.validate() and weekends_input.value:
        ingest_weekends_spinner.set_visibility(True)
        disable_buttons()

        weekends = []
        input_value = weekends_input.value

        if "-" in input_value:
            start_weekend, end_weekend = map(int, input_value.split("-"))
            weekends = list(range(start_weekend, end_weekend + 1))
        else:
            weekends = [int(num) for num in input_value.split(",") if num]

        unique_weekends = list(set(weekends))
        success = await asyncio.to_thread(
            app_main,
            weekends_obj.selected_year,
            unique_weekends,
            cache_only=weekends_obj.cache_only,
            no_cache=weekends_obj.no_cache,
            force_update_database=weekends_obj.force_update_database,
            force_update_fastf1_cache=weekends_obj.force_update_fastf1_cache,
            drop_telemetry_indexes=weekends_obj.drop_telemetry_indexes,
            use_telemetry_binning=weekends_obj.use_telemetry_binning,
            skip_telemetry_ingestion=weekends_obj.skip_telemetry_ingestion,
        )

        if success:
            ui.notify("Ingest weekends successful.", type="positive")
        else:
            ui.notify("Failed to ingest weekends.", type="negative")

        enable_buttons()
        ingest_weekends_spinner.set_visibility(False)


async def ingest_seasons():
    if seasons_input.validate() and seasons_input.value:
        ingest_seasons_spinner.set_visibility(True)
        disable_buttons()

        years = []
        input_value = seasons_input.value

        if "-" in input_value:
            start_year, end_year = map(int, input_value.split("-"))
            years = list(range(start_year, end_year + 1))
        else:
            years = [int(num) for num in input_value.split(",") if num]

        unique_years = list(set(years))

        success = await asyncio.to_thread(
            app_main,
            unique_years,
            cache_only=seasons_obj.cache_only,
            no_cache=seasons_obj.no_cache,
            force_update_database=seasons_obj.force_update_database,
            force_update_fastf1_cache=seasons_obj.force_update_fastf1_cache,
            drop_telemetry_indexes=seasons_obj.drop_telemetry_indexes,
            use_telemetry_binning=seasons_obj.use_telemetry_binning,
            skip_telemetry_ingestion=seasons_obj.skip_telemetry_ingestion,
        )

        if success:
            ui.notify("Ingest seasons successful.", type="positive")
        else:
            ui.notify("Failed to ingest seasons.", type="negative")

    enable_buttons()
    ingest_seasons_spinner.set_visibility(False)


async def fia_scrape():
    """
    Scrapes FIA documents for the specified years.
    """

    if fia_scrape_years.validate() and fia_scrape_years.value:
        fia_scrape_spinner.set_visibility(True)
        disable_buttons()

        years = []
        input_value = fia_scrape_years.value

        if "-" in input_value:
            start_year, end_year = map(int, input_value.split("-"))
            years = list(range(start_year, end_year + 1))
        else:
            years = [int(num) for num in input_value.split(",") if num]

        unique_years = list(set(years))

        try:
            await asyncio.to_thread(scrape_fia_documents, unique_years)
            ui.notify("FIA documents scraping successful.", type="positive")
        except Exception as e:
            ui.notify(f"Failed to scrape FIA documents: {str(e)}", type="negative")

        enable_buttons()
        fia_scrape_spinner.set_visibility(False)


async def fia_download():
    """
    Downloads FIA documents from JSON cache for the specified years.
    """

    if fia_download_years.validate() and fia_download_years.value:
        fia_download_spinner.set_visibility(True)
        disable_buttons()

        years = []
        input_value = fia_download_years.value

        if "-" in input_value:
            start_year, end_year = map(int, input_value.split("-"))
            years = list(range(start_year, end_year + 1))
        else:
            years = [int(num) for num in input_value.split(",") if num]

        unique_years = list(set(years))

        try:
            await asyncio.to_thread(download_fia_documents, unique_years)
            ui.notify("FIA documents download successful.", type="positive")
        except Exception as e:
            ui.notify(f"Failed to download FIA documents: {str(e)}", type="negative")

        enable_buttons()
        fia_download_spinner.set_visibility(False)


async def fia_ingest():
    """
    Ingests FIA documents from JSON cache into the database.
    """

    if fia_ingest_years.validate() and fia_ingest_years.value:
        fia_ingest_spinner.set_visibility(True)
        disable_buttons()

        years = []
        input_value = fia_ingest_years.value

        if "-" in input_value:
            start_year, end_year = map(int, input_value.split("-"))
            years = list(range(start_year, end_year + 1))
        else:
            years = [int(num) for num in input_value.split(",") if num]

        unique_years = list(set(years))

        try:
            success = await asyncio.to_thread(ingest_fia_documents_to_db, unique_years)
            if success:
                ui.notify("FIA documents ingestion successful.", type="positive")
            else:
                ui.notify("FIA documents ingestion failed.", type="negative")
        except Exception as e:
            ui.notify(f"Failed to ingest FIA documents: {str(e)}", type="negative")

        enable_buttons()
        fia_ingest_spinner.set_visibility(False)


async def fia_poll_toggle():
    """
    Toggles FIA polling on/off with a single button.
    """

    global fia_polling_task, fia_polling_active

    if fia_polling_active:
        # Stop polling
        await fia_stop_poll()
    else:
        # Start polling
        await fia_start_poll()


async def fia_start_poll():
    """
    Starts polling for the latest FIA documents for the current year.
    """

    global fia_polling_task, fia_polling_active

    if fia_polling_active:
        ui.notify("FIA polling is already running.", type="warning")
        return

    disable_buttons()

    result = await show_confirmation_dialog(
        message="Start polling for FIA documents? This will run continuously.",
        yes_text="Yes",
        no_text="No",
        yes_color="primary",
    )
    if result:
        try:
            # Start the polling task
            fia_polling_task = asyncio.create_task(fia_poll_gui_compatible())
            fia_polling_active = True

            # Update UI state directly from main thread
            fia_poll_toggle_button.set_text("Stop FIA Polling")
            fia_poll_toggle_button.props("color=red")
            fia_polling_spinner.set_visibility(True)
            fia_ingest_to_db_checkbox.set_enabled(False)
            ui.notify("FIA polling started successfully.", type="positive")
        except Exception as e:
            ui.notify(f"Failed to start FIA documents polling: {str(e)}", type="negative")
            fia_polling_active = False

    # Re-enable other buttons (polling buttons maintain their own state)
    enable_buttons()


async def fia_stop_poll():
    """
    Stops the FIA documents polling.
    """

    global fia_polling_task, fia_polling_active

    if fia_polling_active and fia_polling_task is not None:
        fia_polling_task.cancel()
        try:
            await fia_polling_task
        except asyncio.CancelledError:
            pass
        fia_polling_task = None
        fia_polling_active = False

        # Update UI directly from main thread
        fia_poll_toggle_button.set_text("Start FIA Polling")
        fia_poll_toggle_button.props("color=primary")
        fia_polling_spinner.set_visibility(False)
        fia_ingest_to_db_checkbox.set_enabled(True)
        ui.notify("FIA polling stopped.", type="info")
    else:
        ui.notify("No active FIA polling to stop.", type="warning")


async def fia_poll_gui_compatible():
    """
    GUI-compatible version of FIA polling that doesn't use signal handlers.
    """

    global fia_polling_active

    try:
        # First poll immediately
        await asyncio.to_thread(poll_latest_fia_documents, ingest_to_db=fia_polling_obj.ingest_to_db)

        # Then continue with regular polling
        while fia_polling_active:
            logger.info(f"FIA polling: Waiting {FIA_DOCS_POLL_INTERVAL} seconds...")
            await asyncio.sleep(FIA_DOCS_POLL_INTERVAL)

            if fia_polling_active:  # Check again after sleep
                logger.debug("FIA polling: Starting next poll...")
                await asyncio.to_thread(poll_latest_fia_documents, ingest_to_db=fia_polling_obj.ingest_to_db)
                logger.debug("FIA polling: Poll completed")

    except asyncio.CancelledError:
        logger.info("FIA polling: Polling interrupted.")
        pass  # Expected when stopping
    except Exception as e:
        # Log error but don't use ui.notify from background task
        logger.error(f"FIA polling error: {e}")
        sentry_sdk.capture_exception(e)
    finally:
        fia_polling_active = False

        # Update button state when polling stops due to error
        fia_poll_toggle_button.set_text("Start FIA Polling")
        fia_poll_toggle_button.props("color=primary")
        fia_polling_spinner.set_visibility(False)
        fia_ingest_to_db_checkbox.set_enabled(True)


def validate_years_input(value: str | None) -> str | None:
    """
    Validates a comma-separated string of four-digit years.

    Args:
    - value: The input string to validate.

    Returns:
    - An error message string if validation fails, otherwise None.
    """

    if value is None or value == "":
        return None

    if not re.fullmatch(r"^((?:\d{4})(?:,\d{4})*|(?:\d{4})-(?:\d{4}))?$", value):
        return "Invalid format: only comma-separated four-digit years or a year range \
            (e.g., 2020,2023 or 2020-2023) allowed."

    years = []
    if "-" in value:
        start_year, end_year = map(int, value.split("-"))
        if not (MIN_YEAR <= start_year <= MAX_YEAR) or not (MIN_YEAR <= end_year <= MAX_YEAR):
            return f"Years in range must be between {MIN_YEAR} and {MAX_YEAR} inclusive."
        if start_year > end_year:
            return "Start year cannot be greater than end year."
        years = list(range(start_year, end_year + 1))
    else:
        years = [int(year) for year in value.split(",") if year]

    for year in years:
        if not (MIN_YEAR <= year <= MAX_YEAR):
            return f"Years must be between {MIN_YEAR} and {MAX_YEAR} inclusive."

    return None


def validate_weekends_input(value: str | None) -> str | None:
    """
    Validates a comma-separated string of integer weekends.

    Args:
    - value: The input string to validate.

    Returns:
    - An error message string if validation fails, otherwise None.
    """

    if value is None or value == "":
        return None

    if not re.fullmatch(r"^((?:\d+)(?:,\d+)*|(?:\d+)-(?:\d+))?$", value):
        return "Invalid format: only comma-separated integers or an integer range (e.g., 1,14,20 or 1-10) allowed."

    weekends = []
    if "-" in value:
        start_weekend, end_weekend = map(int, value.split("-"))
        if not (MIN_GPS <= start_weekend <= MAX_GPS) or not (MIN_GPS <= end_weekend <= MAX_GPS):
            return f"Weekends in range must be between {MIN_GPS} and {MAX_GPS} inclusive."
        if start_weekend > end_weekend:
            return "Start weekend cannot be greater than end weekend."
        weekends = list(range(start_weekend, end_weekend + 1))
    else:
        weekends = [int(weekend) for weekend in value.split(",") if weekend]

    for weekend in weekends:
        if not (MIN_GPS <= weekend <= MAX_GPS):
            return f"Weekends must be between {MIN_GPS} and {MAX_GPS} inclusive."

    return None


def validate_sessions_input(value: str | None) -> str | None:
    """
    Validates a comma-separated string of integer sessions.

    Args:
    - value: The input string to validate.

    Returns:
    - An error message string if validation fails, otherwise None.
    """

    if value is None or value == "":
        return None

    if not re.fullmatch(r"^((?:\d+)(?:,\d+)*|(?:\d+)-(?:\d+))?$", value):
        return "Invalid format: only comma-separated integers or an integer range (e.g., 1,3,4 or 1-5) allowed."

    sessions = []
    if "-" in value:
        start_session, end_session = map(int, value.split("-"))
        if not (MIN_SESSIONS <= start_session <= MAX_SESSIONS) or not (MIN_SESSIONS <= end_session <= MAX_SESSIONS):
            return f"Sessions in range must be between {MIN_SESSIONS} and {MAX_SESSIONS} inclusive."
        if start_session > end_session:
            return "Start session cannot be greater than end session."
        sessions = list(range(start_session, end_session + 1))
    else:
        sessions = [int(session) for session in value.split(",") if session]

    for session in sessions:
        if not (MIN_SESSIONS <= session <= MAX_SESSIONS):
            return f"Sessions must be between {MIN_SESSIONS} and {MAX_SESSIONS} inclusive."

    return None


def validate_rounds_input(value: str | None) -> str | None:
    """
    Validates a comma-separated string of integer rounds.

    Args:
    - value: The input string to validate.

    Returns:
    - An error message string if validation fails, otherwise None.
    """

    if value is None or value == "":
        return None

    if not re.fullmatch(r"^((?:\d+)(?:,\d+)*|(?:\d+)-(?:\d+))?$", value):
        return "Invalid format: only comma-separated integers or an integer range (e.g., 1,3,4 or 1-5) allowed."

    rounds = []
    if "-" in value:
        start_round, end_round = map(int, value.split("-"))
        if not (MIN_GPS <= start_round <= MAX_GPS) or not (MIN_GPS <= end_round <= MAX_GPS):
            return f"Rounds in range must be between {MIN_GPS} and {MAX_GPS} inclusive."
        if start_round > end_round:
            return "Start round cannot be greater than end round."
        rounds = list(range(start_round, end_round + 1))
    else:
        rounds = [int(round_num) for round_num in value.split(",") if round_num]

    for round_num in rounds:
        if not (MIN_GPS <= round_num <= MAX_GPS):
            return f"Rounds must be between {MIN_GPS} and {MAX_GPS} inclusive."

    return None


async def db_size():
    """
    Gets the database size and updates the UI label.
    """

    from app.utils.utils import db_size

    try:
        # Run in thread to avoid blocking UI thread
        success = await asyncio.to_thread(db_size)
        reset_countdown()
        if success:
            if db_size_label is not None:
                db_size_label.set_text(str(success))
        else:
            if db_size_label is not None:
                db_size_label.set_text("")
            ui.notify("Failed to get db size.", type="negative")
    except Exception as e:
        logger.error(f"Error getting db size: {e}")
        if db_size_label is not None:
            db_size_label.set_text("")
        ui.notify(f"Failed to get db size: {str(e)}", type="negative")


def reset_countdown():
    """
    Resets the countdown timer.
    """

    countdown.value = DB_SIZE_COUNT_DOWN_SECONDS


async def countdown_tick():
    """
    Decrements the countdown timer and triggers db size ingestion when it reaches zero.
    """

    if countdown.value > 0:
        countdown.value -= 1
    if countdown.value == 0:
        await db_size()
        reset_countdown()


def handle_cache_checkboxes(data_obj, changed_property):
    """
    Handles the cache checkboxes and updates the data object.
    """

    if changed_property == "cache_only" and getattr(data_obj, "cache_only"):
        data_obj.no_cache = False
    elif changed_property == "no_cache" and getattr(data_obj, "no_cache"):
        data_obj.cache_only = False


def clear_logs():
    """
    Clears the logs and resets the download and clear buttons.
    """

    log_element.clear()
    log_storage.clear()
    download_logs_button.set_enabled(False)
    clear_logs_button.set_enabled(False)


with ui.column().classes("items-center w-full"):
    ui.label("Slickery & Chicanery!").classes("text-4xl font-bold")
    ui.label(f"🏎️ SlickTelemetry data ingestion tool v{__version__} 🏎️")

    # Add log level selector at the top
    with ui.row().classes("items-center w-full justify-center"):
        ui.label("Log Level:").classes("mr-2")
        log_level_select = ui.select(VALID_LOG_LEVELS, value=DEFAULT_LOG_LEVEL).bind_value(logging_config, "log_level")
        log_level_select.on_value_change(update_log_level)

with ui.row().classes("w-full flex flex-nowrap"):
    with ui.column().classes("w-1/2 flex-shrink-0"):
        # Sessions
        ui.label("Sessions").classes("text-lg font-semibold")
        with ui.row().classes("justify-left w-full"):
            ui.checkbox("cache_only (-c)").bind_value(sessions_obj, "cache_only").on(
                "update:model-value", lambda: handle_cache_checkboxes(sessions_obj, "cache_only")
            )
            ui.checkbox("no-cache (-n)").bind_value(sessions_obj, "no_cache").on(
                "update:model-value", lambda: handle_cache_checkboxes(sessions_obj, "no_cache")
            )
            ui.checkbox("force_update_database (-f)").bind_value(sessions_obj, "force_update_database")
            ui.checkbox("force_update_fastf1_cache (-g)").bind_value(sessions_obj, "force_update_fastf1_cache")
            ui.checkbox("drop_telemetry_indexes (-d)").bind_value(sessions_obj, "drop_telemetry_indexes")
            ui.checkbox("use_telemetry_binning (-b)").bind_value(sessions_obj, "use_telemetry_binning")
            ui.checkbox("skip_telemetry_ingestion (-s)").bind_value(sessions_obj, "skip_telemetry_ingestion")
        with ui.row().classes("items-center w-full"):
            ingest_sessions_button = ui.button("Ingest Sessions", on_click=ingest_sessions)
            ingest_sessions_spinner = ui.spinner(size="sm").props("color=primary")
            ingest_sessions_spinner.set_visibility(False)
            ui.select([i for i in range(MAX_YEAR, MIN_YEAR - 1, -1)], value=MAX_YEAR).bind_value(
                sessions_obj, "selected_year"
            )
            ui.select([i for i in range(MAX_GPS, MIN_GPS - 1, -1)], value=MAX_GPS).bind_value(
                sessions_obj, "selected_weekend"
            )
            sessions_input = (
                ui.input(
                    label="Sessions",
                    validation=validate_sessions_input,
                    placeholder="1,3,4, ... or 1-5",
                )
                .props("clearable")
                .classes("grow")
            )
        ui.separator()
        # Weekends
        ui.label("Weekends").classes("text-lg font-semibold")
        with ui.row().classes("justify-left w-full"):
            ui.checkbox("cache_only (-c)").bind_value(weekends_obj, "cache_only").on(
                "update:model-value", lambda: handle_cache_checkboxes(weekends_obj, "cache_only")
            )
            ui.checkbox("no-cache (-n)").bind_value(weekends_obj, "no_cache").on(
                "update:model-value", lambda: handle_cache_checkboxes(weekends_obj, "no_cache")
            )
            ui.checkbox("force_update_database (-f)").bind_value(weekends_obj, "force_update_database")
            ui.checkbox("force_update_fastf1_cache (-g)").bind_value(weekends_obj, "force_update_fastf1_cache")
            ui.checkbox("drop_telemetry_indexes (-d)").bind_value(weekends_obj, "drop_telemetry_indexes")
            ui.checkbox("use_telemetry_binning (-b)").bind_value(weekends_obj, "use_telemetry_binning")
            ui.checkbox("skip_telemetry_ingestion (-s)").bind_value(weekends_obj, "skip_telemetry_ingestion")
        with ui.row().classes("items-center w-full"):
            ingest_weekends_button = ui.button("Ingest Weekends", on_click=ingest_weekends)
            ingest_weekends_spinner = ui.spinner(size="sm").props("color=primary")
            ingest_weekends_spinner.set_visibility(False)
            ui.select([i for i in range(MAX_YEAR, MIN_YEAR - 1, -1)], value=MAX_YEAR).bind_value(
                weekends_obj, "selected_year"
            )
            weekends_input = (
                ui.input(
                    label="Weekends",
                    validation=validate_weekends_input,
                    placeholder="1,14,20 or 1-10",
                )
                .props("clearable")
                .classes("grow")
            )
        ui.separator()
        # Seasons
        ui.label("Seasons").classes("text-lg font-semibold")
        with ui.row().classes("justify-left w-full"):
            ui.checkbox("cache_only (-c)").bind_value(seasons_obj, "cache_only").on(
                "update:model-value", lambda: handle_cache_checkboxes(seasons_obj, "cache_only")
            )
            ui.checkbox("no-cache (-n)").bind_value(seasons_obj, "no_cache").on(
                "update:model-value", lambda: handle_cache_checkboxes(seasons_obj, "no_cache")
            )
            ui.checkbox("force_update_database (-f)").bind_value(seasons_obj, "force_update_database")
            ui.checkbox("force_update_fastf1_cache (-g)").bind_value(seasons_obj, "force_update_fastf1_cache")
            ui.checkbox("drop_telemetry_indexes (-d)").bind_value(seasons_obj, "drop_telemetry_indexes")
            ui.checkbox("use_telemetry_binning (-b)").bind_value(seasons_obj, "use_telemetry_binning")
            ui.checkbox("skip_telemetry_ingestion (-s)").bind_value(seasons_obj, "skip_telemetry_ingestion")
        with ui.row().classes("items-center w-full"):
            ingest_seasons_button = ui.button("Ingest Seasons", on_click=ingest_seasons)
            ingest_seasons_spinner = ui.spinner(size="sm").props("color=primary")
            ingest_seasons_spinner.set_visibility(False)
            seasons_input = (
                ui.input(
                    label="Years",
                    validation=validate_years_input,
                    placeholder="2020,2023 or 2020-2023",
                )
                .props("clearable")
                .classes("grow")
            )
        ui.separator()
        # Event Schedule
        ui.label("Event Schedule").classes("text-lg font-semibold")
        with ui.row().classes("justify-left w-full"):
            all_years_checkbox = ui.checkbox("all years (-a)")
        with ui.row().classes("items-center w-full"):
            ingest_event_schedule_button = ui.button("ingest-event-schedule", on_click=ingest_event_schedule)
            ingest_event_schedule_spinner = ui.spinner(size="sm").props("color=primary")
            ingest_event_schedule_spinner.set_visibility(False)
            event_schedule_years = (
                ui.input(
                    label="Years",
                    validation=validate_years_input,
                    placeholder="2020,2023 or 2020-2023",
                )
                .props("clearable")
                .classes("grow")
            )
    ui.separator().props("vertical size=1px")
    with ui.column().classes("flex-1 min-w-0 max-w-1/2"):
        # Destructive Operations
        with ui.row().classes("justify-center w-full"):
            ui.label("Destructive Operations!").classes("text-lg font-semibold text-red-500")
        with ui.row().classes("justify-center w-full"):
            db_clear_button = ui.button("db clean", color="red", on_click=db_clean)
            db_prepare_button = ui.button("db prepare", color="red", on_click=db_prepare)
            drop_telemetry_indexes_button = ui.button(
                "drop telemetry indexes", color="red", on_click=drop_telemetry_indexes
            )
            create_telemetry_indexes_button = ui.button(
                "create telemetry indexes", color="red", on_click=create_telemetry_indexes
            )
        with ui.row().classes("justify-center w-full"):
            clear_fastf1_cache_button = ui.button("clear fastf1 cache", color="red", on_click=clear_fastf1_cache)
            setup_hasura_button = ui.button("setup hasura", color="red", on_click=setup_hasura)
            export_hasura_metadata_button = ui.button(
                "export hasura metadata", color="red", on_click=export_hasura_metadata
            )
        with ui.row().classes("justify-center w-full"):
            delete_telemetry_for_year_button = ui.button(
                "delete telemetry for year", color="red", on_click=delete_telemetry_for_year
            )
            delete_telemetry_for_year_input = ui.input(
                label="Year",
                validation=lambda v: (
                    "Invalid year" if not v.isdigit() or not (MIN_YEAR <= int(v) <= MAX_YEAR) else None
                ),
                placeholder=f"{MIN_YEAR}-{MAX_YEAR}",
            ).props("clearable")
            delete_telemetry_for_year_spinner = ui.spinner(size="sm").props("color=primary")
            delete_telemetry_for_year_spinner.set_visibility(False)
        ui.separator()
        # Custom Jolpica Cache
        ui.label("Custom Jolpica Cache").classes("text-lg font-semibold")
        with ui.row().classes("justify-left w-full"):
            custom_jolpica_all_years_checkbox = ui.checkbox("all years (-a)")
        with ui.row().classes("items-center w-full"):
            custom_jolpica_standings_cache_button = ui.button(
                "Generate Standings Cache", on_click=lambda: custom_jolpica_cache("standings")
            )
            custom_jolpica_laps_cache_button = ui.button(
                "Generate Laps Cache", on_click=lambda: custom_jolpica_cache("laps")
            )
            custom_jolpica_spinner = ui.spinner(size="sm").props("color=primary")
            custom_jolpica_spinner.set_visibility(False)

        with ui.row().classes("items-center w-full"):
            custom_jolpica_years = (
                ui.input(
                    label="Years",
                    validation=validate_years_input,
                    placeholder="2020,2023 or 2020-2023",
                )
                .props("clearable")
                .classes("grow")
            )
            custom_jolpica_rounds = (
                ui.input(
                    label="Rounds (only when single year)",
                    validation=validate_rounds_input,
                    placeholder="1,3,4 or 1-5",
                )
                .props("clearable")
                .classes("grow")
            )
        ui.separator()
        # FIA Documents
        ui.label("FIA Documents").classes("text-lg font-semibold")
        with ui.row().classes("items-center w-full"):
            fia_scrape_button = ui.button("Scrape FIA Documents", on_click=fia_scrape)
            fia_scrape_spinner = ui.spinner(size="sm").props("color=primary")
            fia_scrape_spinner.set_visibility(False)
            fia_scrape_years = (
                ui.input(
                    label="Years",
                    validation=validate_years_input,
                    placeholder="2020,2023 or 2020-2023",
                )
                .props("clearable")
                .classes("grow")
            )
        with ui.row().classes("items-center w-full"):
            fia_download_button = ui.button("Download FIA Documents", on_click=fia_download)
            fia_download_spinner = ui.spinner(size="sm").props("color=primary")
            fia_download_spinner.set_visibility(False)
            fia_download_years = (
                ui.input(
                    label="Years",
                    validation=validate_years_input,
                    placeholder="2020,2023 or 2020-2023",
                )
                .props("clearable")
                .classes("grow")
            )
        with ui.row().classes("items-center w-full"):
            fia_ingest_button = ui.button("Ingest FIA Documents", on_click=fia_ingest)
            fia_ingest_spinner = ui.spinner(size="sm").props("color=primary")
            fia_ingest_spinner.set_visibility(False)
            fia_ingest_years = (
                ui.input(
                    label="Years",
                    validation=validate_years_input,
                    placeholder="2020,2023 or 2020-2023",
                )
                .props("clearable")
                .classes("grow")
            )
        with ui.row().classes("justify-left w-full"):
            fia_ingest_to_db_checkbox = ui.checkbox("Ingest to database").bind_value(fia_polling_obj, "ingest_to_db")
        with ui.row().classes("items-center w-full"):
            fia_poll_toggle_button = ui.button("Start FIA Polling", on_click=fia_poll_toggle, color="primary")
            fia_polling_spinner = ui.spinner(size="sm").props("color=primary")
            fia_polling_spinner.set_visibility(False)  # Initially hidden
ui.separator()
# Logs
with ui.row().classes("items-center w-full"):
    ui.button("Ingest DB Size", on_click=lambda: asyncio.create_task(db_size())).classes("rounded").props(
        "color=primary"
    )
    ui.label("DB Size: ").classes("font-mono")
    db_size_label = ui.label("").classes("font-mono")
    ui.timer(1.0, countdown_tick)

    ui.label("Logs").classes("ml-auto")
    clear_logs_button = ui.button(icon="delete", color="red").classes("rounded")
    download_logs_button = ui.button(
        icon="download_for_offline",
        color="primary",
        on_click=lambda: ui.download.content("\n".join(log_storage), "logs.txt"),
    ).classes("rounded")
with ui.column().classes("w-full"):
    log_element = ui.log().classes("w-full h-96 border overflow-auto")
    loguru_handler.log_elements.append(log_element)
    log_element.on("destroy", lambda le=log_element: loguru_handler.log_elements.remove(le))


# Initialize global logging and attach the GUI sink at the default level
configure_logging(DEFAULT_LOG_LEVEL)
app_state.loguru_handler_id = logger.add(loguru_handler, level=DEFAULT_LOG_LEVEL, format="{time} | {message}")


clear_logs_button.on_click(clear_logs)


@app.get("/health")
def health_check_endpoint():
    """
    Health check endpoint for the GUI.
    """

    return {"status": "ok", "version": __version__}


ui.run(port=54321, dark=True, title="Slickery & Chicanery!", favicon="assets/favicon.ico")
