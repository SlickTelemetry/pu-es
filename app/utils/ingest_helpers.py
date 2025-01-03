import datetime
import uuid

import fastf1
import fastf1.core
import pandas as pd
from rich.progress import BarColumn, Progress, TextColumn

from app.utils.constants import (
    CIRCUITS_TABLE,
    CONSTRUCTORS_TABLE,
    DRIVER_SESSIONS_TABLE,
    DRIVERS_TABLE,
    EVENTS_TABLE,
    LAPS_TABLE,
    RESULTS_TABLE,
    SESSIONS_TABLE,
    TELEMETRY_DATA_UPLOAD_BATCH_SIZE,
    TRACK_STATUS_TABLE,
    WEATHER_TABLE,
)
from app.utils.db_clients import SupabaseClient
from app.utils.logger import logger

from ..models import (
    Circuit,
    Constructor,
    Driver,
    DriverSession,
    Event,
    Lap,
    RaceControlMessage,
    Result,
    Session,
    Telemetry,
    TrackStatus,
    Weather,
)
from .utils import (
    bulk_insert_telemetry_data,
    check_round_exists,
    convert_to_milliseconds,
    find_in_table,
    insert_into_table,
    validate_float,
)


def load_session_data(year: int, grand_prix: int, session_number: int):
    """
    Load session data for a given year, grand prix, and session number.

    Args:
    - year: The year of the session.
    - grand_prix: The name of the grand prix.
    - session_number: The number of the session.

    Returns:
    - session: The loaded session data.

    Raises:
    - Exception: If there is an error while loading the session data.
    """

    try:
        if check_round_exists(year, grand_prix):
            session = fastf1.get_session(year, grand_prix, session_number)
            session.load()

            return session
        else:
            logger.error(f"No data available for round {grand_prix} in the year {year}.")
            return None
    except Exception as e:
        logger.error(f"Failed to load session data: {e}")
        exit(1)


def insert_event_data(session: fastf1.core.Session):
    """
    Insert event data into the events table.

    Args:
    - session: The session object containing event data.

    Returns:
    - event_id: The generated event ID.
    """

    event_id = str(uuid.uuid4())
    event_date = session.event["EventDate"]
    date_str = str(event_date.to_pydatetime().isoformat())
    year = int(event_date.year)

    # Check for existing event
    existing_event = find_in_table(EVENTS_TABLE, "date", date_str)

    if existing_event and len(existing_event) > 0:
        logger.warning(f"Event data for {session.event['OfficialEventName']} already exists.")

        return str(existing_event[0]["id"])
    else:
        logger.debug(f"Inserting event data for {session.event['OfficialEventName']}")
        event_data = Event(
            id=event_id,
            round_number=int(session.event["RoundNumber"]),
            country=session.event["Country"],
            location=session.event["Location"],
            official_name=session.event["OfficialEventName"],
            name=session.event["EventName"],
            date=date_str,
            year=year,
            format=session.event["EventFormat"],
            f1_api_support=session.event["F1ApiSupport"],
        )
        insert_into_table(EVENTS_TABLE, event_data.model_dump())
        logger.debug(f"Event data inserted for {session.event['OfficialEventName']}")

        return event_id


def insert_circuit_data(session: fastf1.core.Session):
    """
    Inserts circuit data into the database.

    Args:
    - session: The session object containing the circuit information.

    Returns:
    - circuit_id: The ID of the inserted circuit.
    """

    circuit_id = str(uuid.uuid4())
    circuit_key = session.session_info["Meeting"]["Circuit"]["Key"]

    # Check if circuit already exists
    existing_circuit = find_in_table(CIRCUITS_TABLE, "f1_key", circuit_key)

    if existing_circuit and len(existing_circuit) > 0:
        logger.warning(f"Circuit with F1 key {circuit_key} already exists.")

        return str(existing_circuit[0]["id"])
    else:
        logger.debug(f"Inserting circuit data for {session.event['Location']}")
        circuit_data = Circuit(
            id=circuit_id,
            f1_key=circuit_key,
            name=session.event["Location"],
            country=session.event["Country"],
            location=session.event["Location"],
        )
        insert_into_table(CIRCUITS_TABLE, circuit_data.model_dump())
        logger.debug(f"Circuit data inserted for {session.event['Location']}")

        return circuit_id


def insert_session_data(session: fastf1.core.Session, event_id: str, circuit_id: str):
    """
    Insert session data into the database.

    Args:
    - session: The session object containing the session data.
    - event_id: The ID of the event associated with the session.
    - circuit_id: The ID of the circuit associated with the session.

    Returns:
    - session_id: The ID of the inserted session.
    """

    session_id = str(uuid.uuid4())
    scheduled_start = session.date

    # Assuming the scheduled_start is in the local timezone of the event
    if scheduled_start.tzinfo is None:
        scheduled_start = scheduled_start.tz_localize("UTC")  # or appropriate timezone
    scheduled_start_utc = scheduled_start.astimezone(datetime.timezone.utc)

    logger.debug(f"Inserting session data for {session.name}")

    name = str(session.name).strip().replace(" ", "_")
    session_data = Session(
        id=session_id,
        date=scheduled_start.isoformat(),
        name=name,
        scheduled_start_time=scheduled_start.isoformat(),
        scheduled_start_time_utc=scheduled_start_utc.isoformat(),
        scheduled_laps=int(session.event.get("NumberOfLaps", 0)),
        start_time=scheduled_start.isoformat(),
        total_laps=session.total_laps,
        event_id=event_id,
        circuit_id=circuit_id,
    )
    insert_into_table(SESSIONS_TABLE, session_data.model_dump())
    logger.debug(f"Session data inserted for {session.name}")

    return session_id


def insert_drivers_and_sessions(session: fastf1.core.Session, session_id: str):
    """
    Inserts drivers and driver sessions into the database.

    Args:
    - session: The session object.
    - session_id: The ID of the session.

    Returns:
    - (driver_map, driver_session_map): A tuple containing two dictionaries.
        - The first dictionary maps driver numbers to driver IDs.
        - The second dictionary maps driver numbers to driver session IDs.
    """

    drivers = session.drivers
    driver_map = {}  # Map driver number to driver ID
    driver_session_map = {}  # Map driver number to driver_session ID

    for drv in drivers:
        driver_info = session.get_driver(drv)
        driver_id = str(uuid.uuid4())
        driver_map[drv] = driver_id  # Map for later use

        # Check if driver already exists
        existing_driver = find_in_table(DRIVERS_TABLE, "number", driver_info["DriverNumber"])

        if existing_driver and len(existing_driver) > 0:
            driver_id = existing_driver[0]["id"]
            driver_map[drv] = driver_id
            logger.warning(f"Driver with number {driver_info['DriverNumber']} already exists.")
        else:
            # Insert into 'drivers' table
            logger.debug(f"Inserting driver data for {driver_info['FullName']}")
            driver_data = Driver(
                id=driver_id,
                number=driver_info["DriverNumber"],
                broadcast_name=driver_info["BroadcastName"],
                full_name=driver_info["FullName"],
                abbreviation=driver_info["Abbreviation"],
                ergast_id=driver_info["DriverId"],
                first_name=driver_info["FirstName"],
                last_name=driver_info["LastName"],
                headshot_url=driver_info["HeadshotUrl"],
                country_code=driver_info["CountryCode"],
                date_of_birth=None,  # If available
                nationality=None,  # If available
            )
            insert_into_table(DRIVERS_TABLE, driver_data.model_dump())
            logger.debug(f"Driver data inserted for {driver_info['FullName']}")

        # Insert into 'driver_sessions' table
        logger.debug(f"Inserting driver session data for {driver_info['FullName']}")
        driver_session_id = str(uuid.uuid4())
        driver_session_data = DriverSession(
            id=driver_session_id,
            driver_id=driver_id,
            session_id=session_id,
            constructor_id=None,  # Will handle constructors next
        )
        insert_into_table(DRIVER_SESSIONS_TABLE, driver_session_data.model_dump())
        logger.debug(f"Driver session data inserted for {driver_info['FullName']}")
        driver_session_map[drv] = driver_session_id

    return driver_map, driver_session_map


def insert_constructors(session: fastf1.core.Session):
    """
    Insert constructors into the 'constructors' table.

    Args:
    - session: The session object containing the results.

    Returns:
    - constructor_map: A dictionary mapping constructor names to constructor IDs.
    """

    constructors = session.results["TeamName"].unique()
    constructor_map = {}  # Map constructor name to constructor ID
    constructor_data_list = []

    for constructor_name in constructors:
        constructor_id = str(uuid.uuid4())
        constructor_map[constructor_name] = constructor_id

        # Get constructor details from session.results
        constructor_row = session.results[session.results["TeamName"] == constructor_name].iloc[0]
        color = constructor_row.get("TeamColor", None)
        ergast_id = constructor_row.get("TeamId", None)

        # Check if constructor already exists
        existing_constructor = find_in_table(CONSTRUCTORS_TABLE, "name", constructor_name)

        if existing_constructor and len(existing_constructor) > 0:
            constructor_map[constructor_name] = existing_constructor[0]["id"]
            logger.warning(f"Constructor with name {constructor_name} already exists.")
        else:
            constructor_data = Constructor(
                id=constructor_id,
                name=constructor_name,
                color=color,
                ergast_id=ergast_id,
                start_year=None,  # If available
                engine=None,  # If available
                nationality=None,  # If available
            )
            constructor_data_list.append(constructor_data.model_dump())

    # bulk insert if there are any new constructors
    if len(constructor_data_list) > 0:
        logger.debug("Inserting constructor data")
        insert_into_table(CONSTRUCTORS_TABLE, constructor_data_list)
        logger.debug("Constructor data inserted")

    return constructor_map


def update_driver_sessions_with_constructor(
    session: fastf1.core.Session, session_id: str, driver_map: dict, constructor_map: dict
):
    """
    Updates the 'driver_sessions' table with the corresponding constructor_id for each driver in the session.

    Args:
    - session: The session object containing the drivers.
    - driver_map: A dictionary mapping driver names to driver IDs.
    - constructor_map: A dictionary mapping constructor names to constructor IDs.

    Raises:
    - Exception: If an error occurs while updating the 'driver_sessions' table.
    """

    supabase = SupabaseClient.get_client()
    if supabase is not None:
        for drv in session.drivers:
            driver_info = session.get_driver(drv)
            driver_id = driver_map[drv]
            constructor_name = driver_info["TeamName"]
            constructor_id = constructor_map[constructor_name]

            # Update 'driver_sessions' table
            try:
                logger.debug(f"Updating driver_sessions for driver {driver_id} with constructor {constructor_id}")
                response = (
                    supabase.table(DRIVER_SESSIONS_TABLE)
                    .update({"constructor_id": constructor_id})
                    .eq("driver_id", driver_id)
                    .eq("session_id", session_id)
                    .execute()
                )
                if hasattr(response, "error") and response.error:
                    logger.error(f"Error updating driver_sessions for driver {driver_id}: {response.error}")
                else:
                    logger.debug(f"Driver {driver_id} updated with constructor {constructor_id}")
            except Exception as e:
                logger.error(f"Exception when updating driver_sessions: {e}")


def insert_results(session: fastf1.core.Session, driver_session_map: dict):
    """
    Inserts the results data into the 'results' table.

    Args:
    - session: The session data.
    - driver_session_map: A dictionary mapping driver numbers to driver session IDs.
    """

    if session.results.empty:
        logger.error("No results data available.")

        return

    results_list = []
    for _, result in session.results.iterrows():
        result_id = str(uuid.uuid4())
        driver_session_id = str(driver_session_map.get(result["DriverNumber"]))

        result_data = Result(
            id=result_id,
            finishing_position=result.get("FinishingPosition"),
            classified_position=result["ClassifiedPosition"],
            grid_position=validate_float(result, "GridPosition"),
            q1_time=convert_to_milliseconds(result.get("Q1Time")),
            q2_time=convert_to_milliseconds(result.get("Q2Time")),
            q3_time=convert_to_milliseconds(result.get("Q3Time")),
            total_race_time=convert_to_milliseconds(result.get("TotalRaceTime")),
            status=result["Status"],
            points=validate_float(result, "Points"),
            driver_session_id=driver_session_id,
        )
        results_list.append(result_data.model_dump())

    # bulk insert
    logger.debug("Inserting results data")
    insert_into_table(RESULTS_TABLE, results_list)
    logger.debug("Results data inserted")


def insert_laps_data(session: fastf1.core.Session, driver_session_map: dict):
    """
    Insert laps data into the database.

    Args:
    - session: The session object containing laps data.
    - driver_session_map: A dictionary mapping driver numbers to driver session IDs.
    """

    laps = session.laps
    if laps.empty:
        logger.error("No lap data available.")

        return
    laps = laps.reset_index(drop=True)

    lap_data_list = []
    for _, lap in laps.iterrows():
        lap_id = str(uuid.uuid4())
        driver_number = lap["DriverNumber"]
        driver_session_id = str(driver_session_map.get(driver_number))

        lap_data = Lap(
            id=lap_id,
            session_time=convert_to_milliseconds(lap["Time"]),
            lap_time=convert_to_milliseconds(lap["LapTime"]),
            lap_number=int(lap["LapNumber"]),
            stint=validate_float(lap, "Stint"),
            pitout_time=convert_to_milliseconds(lap["PitOutTime"]),
            pitin_time=convert_to_milliseconds(lap["PitInTime"]),
            sector1=convert_to_milliseconds(lap["Sector1Time"]),
            sector2=convert_to_milliseconds(lap["Sector2Time"]),
            sector3=convert_to_milliseconds(lap["Sector3Time"]),
            sector1_ts=convert_to_milliseconds(lap["Sector1SessionTime"]),
            sector2_ts=convert_to_milliseconds(lap["Sector2SessionTime"]),
            sector3_ts=convert_to_milliseconds(lap["Sector3SessionTime"]),
            speed_trap_sector1=(float(lap["SpeedI1"]) if pd.notnull(lap["SpeedI1"]) else None),
            speed_trap_sector2=(float(lap["SpeedI2"]) if pd.notnull(lap["SpeedI2"]) else None),
            speed_trap_fastest_lap=(float(lap["SpeedFL"]) if pd.notnull(lap["SpeedFL"]) else None),
            speed_trap_straight=(float(lap["SpeedST"]) if pd.notnull(lap["SpeedST"]) else None),
            is_personal_best=bool(lap["IsPersonalBest"]),
            compound=None,
            tyre_life=int(lap["TyreLife"]) if pd.notnull(lap["TyreLife"]) else None,
            fresh_tyre=bool(lap["FreshTyre"]) if pd.notnull(lap["FreshTyre"]) else None,
            is_accurate=bool(lap["IsAccurate"]),
            driver_session_id=driver_session_id,
        )
        # Set the compound attribute separately
        if pd.notnull(lap["Compound"]):
            try:
                lap_data.compound = str(lap["Compound"])
            except Exception:
                lap_data.compound = None
        else:
            lap_data.compound = None
        lap_data_list.append(lap_data.model_dump())

    # bulk insert
    logger.debug("Inserting lap data")
    insert_into_table(LAPS_TABLE, lap_data_list)
    logger.debug("Lap data inserted")


def insert_weather_data(session: fastf1.core.Session, session_id: str):
    """
    Insert weather data into the database.

    Args:
    - session: The session object containing weather data.
    - session_id: The ID of the session.
    """

    weather = session.weather_data
    if weather.empty:
        logger.error("No weather data available.")

        return
    weather = weather.reset_index(drop=True)

    weather_data_list = []
    for _, row in weather.iterrows():
        weather_data_id = str(uuid.uuid4())
        weather_data = Weather(
            id=weather_data_id,
            session_time=convert_to_milliseconds(row["Time"]),
            humidity=float(row["Humidity"]),
            track_temperature=float(row["TrackTemp"]),
            air_temperature=float(row["AirTemp"]),
            pressure=float(row["Pressure"]),
            rainfall=bool(row["Rainfall"]),
            wind_direction=int(row["WindDirection"]),
            wind_speed=float(row["WindSpeed"]),
            session_id=session_id,
        )
        weather_data_list.append(weather_data.model_dump())

    # bulk insert
    logger.debug("Inserting weather data")
    insert_into_table(WEATHER_TABLE, weather_data_list)
    logger.debug("Weather data inserted")


def insert_telemetry_data(session: fastf1.core.Session, driver_session_map: dict):
    """
    Insert telemetry data into the database.

    Args:
    - session: The session object containing the telemetry data.
    - driver_session_map: A dictionary mapping driver objects to session IDs.
    """

    telemetry_data_list = []

    total_rows = sum(
        len(session.laps.pick_drivers(drv).get_telemetry())
        for drv in session.drivers
        if not session.laps.pick_drivers(drv).empty
    )

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TextColumn("{task.completed:,}/{task.total:,} rows"),
    ) as progress:
        task = progress.add_task("Inserting telemetry data", total=total_rows)

        logger.debug("Inserting telemetry data")
        for drv in session.drivers:
            driver_session_id = driver_session_map[drv]

            if session.laps.pick_drivers(drv).empty:
                logger.error(f"No telemetry data for driver {drv}")
                continue

            # Get telemetry data
            try:
                tel = session.laps.pick_drivers(drv).get_telemetry()
            except Exception as e:
                logger.error(f"No telemetry data for driver {drv}: {e}")
                continue

            tel = tel.reset_index(drop=True)
            for _, row in tel.iterrows():
                telemetry_id = str(uuid.uuid4())
                telemetry_data = Telemetry(
                    id=telemetry_id,
                    date=row["Date"].to_pydatetime().isoformat(),
                    session_time=convert_to_milliseconds(row["SessionTime"]),
                    time=convert_to_milliseconds(row["Time"]),
                    source=str(row["Source"]),
                    driver_ahead=str(row["DriverAhead"]),
                    distance_to_driver_ahead=float(row["DistanceToDriverAhead"]),
                    distance=float(row["Distance"]),
                    relative_distance=float(row["RelativeDistance"]),
                    x=float(row["X"]),
                    y=float(row["Y"]),
                    z=float(row["Z"]),
                    status=str(row["Status"]),
                    speed=float(row["Speed"]),
                    drs=int(row["DRS"]),
                    rpm=int(row["RPM"]),
                    gear=int(row["nGear"]),
                    throttle=float(row["Throttle"]),
                    brake=bool(row["Brake"]),
                    driver_session_id=driver_session_id,
                )
                telemetry_data_list.append(telemetry_data.model_dump())

                # Insert in batches of batch_size
                if len(telemetry_data_list) >= TELEMETRY_DATA_UPLOAD_BATCH_SIZE:
                    # insert_into_table("telemetry", telemetry_data_list)
                    bulk_insert_telemetry_data(telemetry_data_list)
                    progress.update(task, advance=len(telemetry_data_list))
                    telemetry_data_list = []

            # Insert any remaining data (ie 0 < len < 10000) after each driver's telemertry data
            if len(telemetry_data_list) > 0:
                # insert_into_table("telemetry", telemetry_data_list)
                bulk_insert_telemetry_data(telemetry_data_list)
                progress.update(task, advance=len(telemetry_data_list))
                telemetry_data_list = []

        # Final check for any leftover data
        if len(telemetry_data_list) > 0:
            # insert_into_table("telemetry", telemetry_data_list)
            bulk_insert_telemetry_data(telemetry_data_list)
            progress.update(task, advance=len(telemetry_data_list))
            telemetry_data_list = []

        logger.debug("Telemetry data inserted")


def insert_track_status(session: fastf1.core.Session, session_id: str):
    """
    Insert track status data into the database.

    Args:
    - session: The session object containing track status data.
    - session_id: The ID of the session.
    """

    if session.track_status.empty:
        logger.warning("No track status data available.")

        return

    track_status_list = []
    for _, status in session.track_status.iterrows():
        track_status_id = str(uuid.uuid4())
        track_status_data = TrackStatus(
            id=track_status_id,
            session_time=convert_to_milliseconds(status["Time"]),
            status=status["Status"],
            message=status["Message"],
            session_id=session_id,
        )
        track_status_list.append(track_status_data.model_dump())

    # bulk insert
    logger.debug("Inserting track status data")
    insert_into_table(TRACK_STATUS_TABLE, track_status_list)
    logger.debug("Track status data inserted")


def insert_race_control_messages(session: fastf1.core.Session, session_id: str):
    """
    Inserts race control messages into the database.

    Args:
    - session: The session data containing race control messages.
    - session_id: The ID of the session.
    """

    if session.race_control_messages.empty:
        logger.warning("No race control messages available.")

        return

    race_control_messages_list = []
    for _, message in session.race_control_messages.iterrows():
        race_control_message_id = str(uuid.uuid4())
        flag = message.get("Flag", None)
        if flag is not None:
            flag = str(flag).strip().replace(" ", "_")

        race_control_message = RaceControlMessage(
            id=race_control_message_id,
            time=message["Time"].to_pydatetime().isoformat(),
            category=message.get("Category", None),
            message=message["Message"],
            status=message.get("Status", None),
            flag=flag,
            scope=message.get("Scope", None),
            sector=validate_float(message, "Sector"),
            racing_number=message.get("RacingNumber", None),
            session_id=session_id,
        )
        race_control_messages_list.append(race_control_message.model_dump())

    # bulk insert
    logger.debug("Inserting race control messages")
    insert_into_table("race_control_messages", race_control_messages_list)
    logger.debug("Race control messages inserted")
