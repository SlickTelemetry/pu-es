import reflex as rx

from app.main import main
from app.utils.constants import (
    MAX_GPS,
    MAX_SESSIONS,
    MAX_YEAR,
    MIN_GPS,
    MIN_SESSIONS,
    MIN_YEAR,
)


class AppState(rx.State):
    is_running: bool = False
    current_operation: str = ""
    logs: str = ""

    sessions_cache_only_enabled: bool = False
    sessions_force_update_enabled: bool = False
    sessions_drop_telemetry_indexes_enabled: bool = False

    weekends_cache_only_enabled: bool = False
    weekends_force_update_enabled: bool = False
    weekends_drop_telemetry_indexes_enabled: bool = False

    seasons_cache_only_enabled: bool = False
    seasons_force_update_enabled: bool = False
    seasons_drop_telemetry_indexes_enabled: bool = False

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        from loguru import logger

        # Custom log handler to update the logs attribute
        def log_handler(message):
            self.logs += message + "\n"

        # Add the custom log handler to Loguru
        logger.add(log_handler, level="INFO")

    @rx.event(background=True)
    async def run_operation_from_gui(self, operation_name: str):
        """
        Run the operation selected in the GUI.
        """

        run_operation: bool = False

        match operation_name:
            case "Sessions":
                async with self:
                    sessions_input_state: SessionsInputState = await self.get_state(SessionsInputState)
                    if sessions_input_state.is_input_error or sessions_input_state.text.strip() == "":
                        yield rx.toast.error("Invalid sessions input.")
                    else:
                        sessions_input = sessions_input_state.text
                        unique_sessions_input_list = list(set(map(int, sessions_input.split(","))))

                        sessions_year_select_state: SessionsYearSelectState = await self.get_state(
                            SessionsYearSelectState
                        )
                        sessions_weekend_select_state: SessionsWeekendSelectState = await self.get_state(
                            SessionsWeekendSelectState
                        )
                        selected_year = sessions_year_select_state.selected_year
                        selected_weekend = sessions_weekend_select_state.selected_weekend

                        run_operation = True

                if run_operation:
                    sucess = main(selected_year, selected_weekend, unique_sessions_input_list)
                    if sucess:
                        yield rx.toast.success("Sessions ingested successfully.")
                    else:
                        yield rx.toast.error("Error ingesting sessions.")

                        yield rx.toast.success("Sessions ingested successfully.")
            case "Weekends":
                async with self:
                    weekends_input_state: WeekendsInputState = await self.get_state(WeekendsInputState)
                    if weekends_input_state.is_input_error or weekends_input_state.text.strip() == "":
                        yield rx.toast.error("Invalid weekends input.")
                    else:
                        weekends_input = weekends_input_state.text
                        unique_weekends_input_list = list(set(map(int, weekends_input.split(","))))

                        weekends_year_select_state: WeekendsYearSelectState = await self.get_state(
                            WeekendsYearSelectState
                        )
                        selected_year = weekends_year_select_state.selected_year

                        run_operation = True

                if run_operation:
                    sucess = main(selected_year, unique_weekends_input_list)
                    if sucess:
                        yield rx.toast.success("Weekends ingested successfully.")
                    else:
                        yield rx.toast.error("Error ingesting weekends.")

                        yield rx.toast.success("Sessions ingested successfully.")
            case "Seasons":
                async with self:
                    seasons_input_state: SeasonsInputState = await self.get_state(SeasonsInputState)
                    if seasons_input_state.is_input_error or seasons_input_state.text.strip() == "":
                        yield rx.toast.error("Invalid seasons input.")
                    else:
                        seasons_input = seasons_input_state.text
                        unique_seasons_input_list = list(set(map(int, seasons_input.split(","))))

                        run_operation = True

                if run_operation:
                    sucess = main(unique_seasons_input_list)
                    if sucess:
                        yield rx.toast.success("Sessions ingested successfully.")
                    else:
                        yield rx.toast.error("Error ingesting seasons.")

                        yield rx.toast.success("Sessions ingested successfully.")
            case "db-clean":
                from app.utils.utils import db_clean

                success = db_clean()
                if success:
                    yield rx.toast.success("Database cleaned successfully.")
                else:
                    yield rx.toast.error("Failed to clean the database.")

            case "db-prepare":
                from app.utils.utils import db_prepare

                success = db_prepare()
                if success:
                    yield rx.toast.success("Database is prepared.")
                else:
                    yield rx.toast.error("Failed to prepare the database.")

            case "clear-fastf1-cache":
                from app.utils.constants import FASTF1_CACHE_DIR
                from app.utils.utils import delete_directory

                success = delete_directory(FASTF1_CACHE_DIR)
                if success:
                    yield rx.toast.success("FastF1 cache cleared successfully.")
                else:
                    yield rx.toast.error("Failed to clear FastF1 cache.")

            case "drop-telemetry-indexes":
                from app.utils.utils import drop_telemetry_indexes

                success = drop_telemetry_indexes()
                if success:
                    yield rx.toast.success("Telemetry indexes dropped successfully.")
                else:
                    yield rx.toast.error("Failed to drop telemetry indexes.")

            case "create-telemetry-indexes":
                from app.utils.utils import create_telemetry_indexes

                success = create_telemetry_indexes()
                if success:
                    yield rx.toast.success("Telemetry indexes created successfully.")
                else:
                    yield rx.toast.error("Failed to create telemetry indexes.")

            case "setup-hasura":
                from app.utils.utils import setup_hasura

                success = setup_hasura()
                if success:
                    yield rx.toast.success("Telemetry indexes created successfully.")
                else:
                    yield rx.toast.error("Failed to create telemetry indexes.")

            case "event-schedule":
                from app.utils.ingest_helpers import insert_event_schedule

                async with self:
                    seasons_input_state = await self.get_state(SeasonsInputState)
                    if seasons_input_state.is_input_error or seasons_input_state.text.strip() == "":
                        yield rx.toast.error("Invalid seasons input.")
                    else:
                        seasons_input = seasons_input_state.text
                        unique_seasons_input_list = list(set(map(int, seasons_input.split(","))))

                        run_operation = True

                if run_operation:
                    success = insert_event_schedule(unique_seasons_input_list)

                    if success:
                        yield rx.toast.success("Sessions ingested successfully.")
                    else:
                        yield rx.toast.error("Error ingesting seasons.")

                        yield rx.toast.success("Sessions ingested successfully.")

            case _:
                yield rx.toast.error("Invalid operation selected.")

        async with self:
            self.finish_operation()  # type: ignore[misc]

    @rx.event
    def start_operation(self, operation_name: str):
        self.is_running = True
        self.current_operation = operation_name
        self.logs += f"{self.current_operation} Operation started.\n"
        return AppState.run_operation_from_gui(operation_name)  # type: ignore[misc]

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


class SessionsYearSelectState(rx.State):
    selected_year: int = MAX_YEAR

    @rx.event
    async def on_change(self, selected_year: str):
        self.selected_year = int(selected_year)


class SessionsWeekendSelectState(rx.State):
    selected_weekend: int = MIN_GPS

    @rx.event
    async def on_change(self, selected_weekend: str):
        self.selected_weekend = int(selected_weekend)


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


class WeekendsYearSelectState(rx.State):
    selected_year: int = MAX_YEAR

    @rx.event
    async def on_change(self, selected_year: str):
        self.selected_year = int(selected_year)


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
