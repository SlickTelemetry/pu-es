# Built-in
import datetime
import logging
import math
import time
import uuid
from io import StringIO
from typing import List, Optional, Union

# External
import fastf1
import fastf1.logger
import pandas as pd
import psycopg2
from rich.progress import BarColumn, Progress, TextColumn
from supabase import Client, create_client

# Project
from app.constants import SUPABASE_KEY, SUPABASE_URL, TELEMETRY_DATA_UPLOAD_BATCH_SIZE

# App
from .models import (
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


# Enable Fast-F1 cache (optional but recommended for faster data retrieval)
fastf1.Cache.enable_cache("cache")
fastf1.logger.set_log_level(logging.ERROR)

# Configure logging
logging.basicConfig(level=logging.ERROR, format="%(levelname)s:%(message)s")


try:
    supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
    logging.info("Supabase init successful.")
except Exception as e:
    logging.error(f"Failed to init Supabase: {e}")
    exit(1)


def convert_to_milliseconds(time_str):
    """
    Converts a time string to milliseconds.

    Args:
    - time_str (str): The time string to be converted.

    Returns:
    - int: The time in milliseconds.
    """

    if pd.isnull(time_str):
        return None
    time_obj = pd.to_timedelta(time_str)
    return int(time_obj.total_seconds() * 1000)


def validate_float(text, key):
    """
    Validates a float value in a dictionary.

    Args:
    - text (dict): The dictionary containing the value to be validated.
    - key (str): The key of the value to be validated.

    Returns:
    - float or None: The validated float value, or None if the value is None or NaN.
    """

    value = text.get(key, None)
    if value is None or (isinstance(value, float) and math.isnan(value)):
        value = None
    return value


def find_in_table(table_name, column_name, value):
    """
    Find rows in a table based on a specific column value.

    Args:
    - table_name (str): The name of the table to search in.
    - column_name (str): The name of the column to search in.
    - value (str): The value to search for in the specified column.

    Returns:
    - list: A list of rows matching the search criteria.

    Raises:
    - Exception: If an error occurs during the search process.
    """

    try:
        response = supabase.table(table_name).select("*").eq(column_name, value).execute()
        if hasattr(response, "error") and response.error:
            logging.error(f"Error finding in {table_name}: {response.error}")
        else:
            logging.debug(f"Found {response.count} rows in {table_name}: {response.data}")
            return response.data
    except Exception as e:
        logging.error(f"Exception when finding in {table_name}: {e}")
        raise e


def insert_into_table(table_name, data):
    """
    Insert data into the specified table.

    Args:
    - table_name (str): The name of the table to insert data into.
    - data (dict | list(dict)): The data to be inserted into the table.

    Returns:
    - None

    Raises:
    - Exception: If an error occurs while inserting data into the table.
    """

    try:
        response = supabase.table(table_name).insert(data).execute()
        if hasattr(response, "error") and response.error:
            logging.error(f"Error inserting into {table_name}: {response.error}")
        else:
            logging.debug(f"Inserted {response.count} rows into {table_name}: {response.data}")
    except Exception as e:
        logging.error(f"Exception when inserting into {table_name}: {e}")
        raise e


def bulk_insert_telemetry_data(telemetry_data_list):
    """
    Bulk insert telemetry data into the "telemetry" table using COPY.

    Args:
    - telemetry_data_list (list): A list of dictionaries containing telemetry data.

    Returns:
    - None

    Raises:
    - Exception: If the bulk insert fails.

    """
    buffer = StringIO()

    # Prepare data for copy_from
    for data in telemetry_data_list:
        # Ensure data values are in the correct order matching the table columns
        values = [
            data["id"],
            data["date"],
            data["session_time"],
            data["time"],
            data["source"].value,  # enum
            data["driver_ahead"],
            data["distance_to_driver_ahead"],
            data["distance"],
            data["relative_distance"],
            data["x"],
            data["y"],
            data["z"],
            data["status"].value,  # enum
            data["speed"],
            data["drs"],
            data["rpm"],
            data["gear"],
            data["throttle"],
            data["brake"],
            data["driver_session_id"],
        ]
        # Convert boolean to string representation expected by PostgreSQL
        values = [str(value) if value is not None else "\\N" for value in values]
        buffer.write("\t".join(values) + "\n")
    buffer.seek(0)

    conn = psycopg2.connect(
        host="localhost",
        port=5432,
        database="postgres",
        user="postgres.your-tenant-id",
        password="your-super-secret-and-long-postgres-password",
    )
    cursor = conn.cursor()
    try:
        # Specify the columns in the order they appear in the buffer
        cursor.copy_from(
            buffer,
            "telemetry",
            sep="\t",
            null="\\N",
            columns=(
                "id",
                "date",
                "session_time",
                "time",
                "source",
                "driver_ahead",
                "distance_to_driver_ahead",
                "distance",
                "relative_distance",
                "x",
                "y",
                "z",
                "status",
                "speed",
                "drs",
                "rpm",
                "gear",
                "throttle",
                "brake",
                "driver_session_id",
            ),
        )
        conn.commit()
    except Exception as e:
        conn.rollback()
        logging.error(f"Bulk insert failed: {e}")
        raise e
    finally:
        cursor.close()
        conn.close()


def check_round_validity(year, round):
    """
    Check the validity of a round for a given year.

    Args:
    - year (int): The year of the Formula 1 season.
    - round (int): The round number to check.

    Returns:
    - bool: True if the round is valid, False otherwise.
    """

    event_schedule = fastf1.get_event_schedule(year, include_testing=False)
    return 1 <= round <= len(event_schedule)


def check_round_exists(year, grand_prix):
    """
    Check if a round exists for a given year and grand prix.

    Args:
    - year (int): The year of the round.
    - grand_prix (int): The name of the grand prix.

    Returns:
    - bool: True if the round exists, False otherwise.
    """

    if check_round_validity(year, grand_prix):
        event = fastf1.get_event(year, grand_prix)
        if event is not None:
            return True
    else:
        logging.error(f"Invalid round number: {grand_prix} in the year {year}.")
        return False


def load_session_data(year, grand_prix, session_number):
    """
    Load session data for a given year, grand prix, and session number.

    Args:
    - year (int): The year of the session.
    - grand_prix (int): The name of the grand prix.
    - session_number (int): The number of the session.

    Returns:
    - Session: The loaded session data.

    Raises:
    - Exception: If there is an error while loading the session data.
    """

    try:
        if check_round_exists(year, grand_prix):
            session = fastf1.get_session(year, grand_prix, session_number)
            session.load()
            return session
        else:
            logging.error(f"No data available for round {grand_prix} in the year {year}.")
            return None
    except Exception as e:
        logging.error(f"Failed to load session data: {e}")
        exit(1)


def insert_event_data(session):
    """
    Insert event data into the events table.

    Args:
    - session (Session): The session object containing event data.

    Returns:
    - str: The generated event ID.
    """

    event_id = str(uuid.uuid4())
    event_date = session.event["EventDate"]
    if pd.isnull(event_date):
        date_str = None
        year = None
    else:
        date_str = event_date.to_pydatetime().isoformat()
        year = int(event_date.year)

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
    insert_into_table("events", event_data.model_dump())
    return event_id


def insert_circuit_data(session):
    """
    Inserts circuit data into the database.

    Args:
    - session (Session): The session object containing the circuit information.

    Returns:
    - str: The ID of the inserted circuit.
    """

    circuit_id = str(uuid.uuid4())
    circuit_key = session.session_info["Meeting"]["Circuit"]["Key"]
    circuit_data = Circuit(
        id=circuit_id,
        f1_key=circuit_key,
        name=session.event["Location"],
        country=session.event["Country"],
        location=session.event["Location"],
    )

    # Check if circuit already exists
    existing_circuit = find_in_table("circuits", "f1_key", circuit_key)
    if existing_circuit:
        logging.info(f"Circuit with F1 key {circuit_key} already exists.")
        return existing_circuit[0]["id"]

    insert_into_table("circuits", circuit_data.model_dump())
    return circuit_id


def insert_session_data(session, event_id, circuit_id):
    """
    Insert session data into the database.

    Args:
    - session (Session): The session object containing the session data.
    - event_id (str): The ID of the event associated with the session.
    - circuit_id (str): The ID of the circuit associated with the session.

    Returns:
    - str: The ID of the inserted session.
    """

    session_id = str(uuid.uuid4())
    scheduled_start = session.date

    # Assuming the scheduled_start is in the local timezone of the event
    if scheduled_start.tzinfo is None:
        scheduled_start = scheduled_start.tz_localize("UTC")  # or appropriate timezone
    scheduled_start_utc = scheduled_start.astimezone(datetime.timezone.utc)
    session_data = Session(
        id=session_id,
        date=scheduled_start.isoformat(),
        name=session.name,
        scheduled_start_time=scheduled_start.isoformat(),
        scheduled_start_time_utc=scheduled_start_utc.isoformat(),
        scheduled_laps=int(session.event.get("NumberOfLaps", 0)),
        start_time=scheduled_start.isoformat(),
        total_laps=int(session.laps["LapNumber"].max()) if not session.laps.empty else 0,
        event_id=event_id,
        circuit_id=circuit_id,
    )
    insert_into_table("sessions", session_data.model_dump())

    return session_id


def insert_drivers_and_sessions(session, session_id):
    """
    Inserts drivers and driver sessions into the database.

    Args:
    - session (Session): The session object.
    - session_id (str): The ID of the session.

    Returns:
    - Tuple[Dict[int, str], Dict[int, str]]: A tuple containing two dictionaries.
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

        # Insert into 'drivers' table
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

        # Check if driver already exists
        existing_driver = find_in_table("drivers", "ergast_id", driver_info["DriverId"])
        if existing_driver:
            driver_id = existing_driver[0]["id"]
            driver_map[drv] = driver_id
            logging.info(f"Driver with ergast_id {driver_info['DriverId']} already exists.")
        else:
            insert_into_table("drivers", driver_data.model_dump())

        # Insert into 'driver_sessions' table
        driver_session_id = str(uuid.uuid4())
        driver_session_data = DriverSession(
            id=driver_session_id,
            driver_id=driver_id,
            session_id=session_id,
            constructor_id=None,  # Will handle constructors next
        )
        insert_into_table("driver_sessions", driver_session_data.model_dump())
        driver_session_map[drv] = driver_session_id

    return driver_map, driver_session_map


def insert_constructors(session):
    """
    Insert constructors into the 'constructors' table.

    Args:
    - session (Session): The session object containing the results.

    Returns:
    - dict: A dictionary mapping constructor names to constructor IDs.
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

        # Insert into 'constructors' table
        constructor_data = Constructor(
            id=constructor_id,
            name=constructor_name,
            color=color,
            ergast_id=ergast_id,
            start_year=None,  # If available
            engine=None,  # If available
            nationality=None,  # If available
        )

        # Check if constructor already exists
        existing_constructor = find_in_table("constructors", "ergast_id", ergast_id)
        if existing_constructor:
            constructor_map[constructor_name] = existing_constructor[0]["id"]
            logging.info(f"Constructor with ergast_id {ergast_id} already exists.")
        else:
            constructor_data_list.append(constructor_data.model_dump())

    # bulk insert if there are any new constructors
    if len(constructor_data_list) > 0:
        insert_into_table("constructors", constructor_data_list)

    return constructor_map


def update_driver_sessions_with_constructor(session, session_id, driver_map, constructor_map):
    """
    Updates the 'driver_sessions' table with the corresponding constructor_id for each driver in the session.

    Args:
    - session (Session): The session object containing the drivers.
    - driver_map (dict): A dictionary mapping driver names to driver IDs.
    - constructor_map (dict): A dictionary mapping constructor names to constructor IDs.

    Returns:
    - None

    Raises:
    - Exception: If an error occurs while updating the 'driver_sessions' table.
    """

    for drv in session.drivers:
        driver_info = session.get_driver(drv)
        driver_id = driver_map[drv]
        constructor_name = driver_info["TeamName"]
        constructor_id = constructor_map[constructor_name]

        # Update 'driver_sessions' table
        try:
            response = (
                supabase.table("driver_sessions")
                .update({"constructor_id": constructor_id})
                .eq("driver_id", driver_id)
                .eq("session_id", session_id)
                .execute()
            )
            if hasattr(response, "error") and response.error:
                logging.error(f"Error updating driver_sessions for driver {driver_id}: {response.error}")
            else:
                logging.debug(f"Updated driver_sessions for driver {driver_id} with constructor {constructor_id}")
        except Exception as e:
            logging.error(f"Exception when updating driver_sessions: {e}")


def insert_results(session, driver_session_map):
    """
    Inserts the results data into the 'results' table.

    Args:
    - session (Session): The session data.
    - driver_session_map (dict): A dictionary mapping driver numbers to driver session IDs.

    Returns:
    - None
    """

    if session.results.empty:
        logging.warning("No results data available.")
        return

    results_list = []
    for _, result in session.results.iterrows():
        result_id = str(uuid.uuid4())
        driver_session_id = driver_session_map.get(result["DriverNumber"])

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
    insert_into_table("results", results_list)


def insert_laps_data(session, driver_map, driver_session_map):
    """
    Insert laps data into the database.

    Args:
    - session (Session): The session object containing laps data.
    - driver_map (dict): A dictionary mapping driver numbers to driver objects.
    - driver_session_map (dict): A dictionary mapping driver numbers to driver session IDs.

    Returns:
    - None
    """

    laps = session.laps
    if laps.empty:
        logging.warning("No lap data available.")
        return
    laps = laps.reset_index(drop=True)

    lap_data_list = []
    for _, lap in laps.iterrows():
        lap_id = str(uuid.uuid4())
        driver_number = lap["DriverNumber"]
        driver_session_id = driver_session_map.get(driver_number)

        lap_data = Lap(
            id=lap_id,
            session_time=convert_to_milliseconds(lap["Time"]),
            lap_time=convert_to_milliseconds(lap["LapTime"]),
            lap_number=int(lap["LapNumber"]),
            stint=int(lap["Stint"]),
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
            compound=lap["Compound"].lower() if pd.notnull(lap["Compound"]) else None,
            tyre_life=int(lap["TyreLife"]) if pd.notnull(lap["TyreLife"]) else None,
            fresh_tyre=bool(lap["FreshTyre"]) if pd.notnull(lap["FreshTyre"]) else None,
            is_accurate=bool(lap["IsAccurate"]),
            driver_session_id=driver_session_id,
        )
        lap_data_list.append(lap_data.model_dump())

    # bulk insert
    insert_into_table("laps", lap_data_list)


def insert_weather_data(session, session_id):
    """
    Insert weather data into the database.

    Parameters:
    - session (Session): The session object containing weather data.
    - session_id (str): The ID of the session.

    Returns:
    - None
    """

    weather = session.weather_data
    if weather.empty:
        logging.warning("No weather data available.")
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
    insert_into_table("weather_data", weather_data_list)


def insert_telemetry_data(session, driver_map, driver_session_map):
    """
    Insert telemetry data into the database.

    Args:
    - session (Session): The session object containing the telemetry data.
    - driver_map (dict): A dictionary mapping driver names to driver objects.
    - driver_session_map (dict): A dictionary mapping driver objects to session IDs.

    Returns:
    - None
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

        for drv in session.drivers:
            driver_session_id = driver_session_map[drv]

            if session.laps.pick_drivers(drv).empty:
                logging.warning(f"No telemetry data for driver {drv}")
                continue

            # Get telemetry data
            try:
                tel = session.laps.pick_drivers(drv).get_telemetry()
            except Exception as e:
                logging.warning(f"No telemetry data for driver {drv}: {e}")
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
                    driver_ahead=None,
                    distance_to_driver_ahead=None,
                    distance=float(row["Distance"]),
                    relative_distance=None,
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


def insert_track_status(session, session_id):
    """
    Insert track status data into the database.

    Args:
    - session (Session): The session object containing track status data.
    - session_id (str): The ID of the session.

    Returns:
    - None
    """

    if session.track_status.empty:
        logging.warning("No track status data available.")
        return

    track_status_list = []
    for _, status in session.track_status.iterrows():
        track_status_id = str(uuid.uuid4())
        track_status_data = TrackStatus(
            id=track_status_id,
            session_time=status["Time"].isoformat(),
            status=status["Status"],
            message=status["Message"],
            session_id=session_id,
        )
        track_status_list.append(track_status_data.model_dump())

    # bulk insert
    insert_into_table("track_status", track_status_list)


def insert_race_control_messages(session, session_id):
    """
    Inserts race control messages into the database.

    Args:
    - session (Session): The session data containing race control messages.
    - session_id (str): The ID of the session.

    Returns:
    - None
    """

    if session.race_control_messages.empty:
        logging.warning("No race control messages available.")
        return

    race_control_messages_list = []
    for _, message in session.race_control_messages.iterrows():
        race_control_message_id = str(uuid.uuid4())
        race_control_message = RaceControlMessage(
            id=race_control_message_id,
            time=message["Time"].to_pydatetime().isoformat(),
            category=message.get("Category", None),
            message=message["Message"],
            status=message.get("Status", None),
            flag=message.get("Flag", None),
            scope=message.get("Scope", None),
            sector=validate_float(message, "Sector"),
            racing_number=message.get("RacingNumber", None),
            session_id=session_id,
        )
        race_control_messages_list.append(race_control_message.model_dump())

    # bulk insert
    insert_into_table("race_control_messages", race_control_messages_list)


def main(
    year: Union[int, List[int]],
    grand_prix: Optional[Union[int, List[int]]] = None,
    session_number: Optional[Union[int, List[int]]] = None,
):
    """
    Populates data for a specific session, weekend, or season based on the provided arguments.

    Args:
    - year (Union[int, List[int]]): The year or list of years for the data to be populated.
    - grand_prix (Optional[Union[int, List[int]]]): The number or list of Grand Prix. If not provided, data will be populated for all Grand Prix in the given year(s).
    - session_number (Optional[Union[int, List[int]]]): The number or list of session numbers. If not provided, data will be populated for all sessions in the given Grand Prix.

    Returns:
    - None
    """

    def process_session(session):
        """
        Processes the given session data and inserts it into the respective database tables.

        Args:
        - session (Session): The session data to be processed.

        Returns:
        - None
        """

        if session is not None:
            # Insert data into 'events' table
            event_id = insert_event_data(session)

            # Insert data into 'circuits' table
            circuit_id = insert_circuit_data(session)

            # Insert data into 'sessions' table
            session_id = insert_session_data(session, event_id, circuit_id)

            # Insert drivers and driver_sessions
            driver_map, driver_session_map = insert_drivers_and_sessions(session, session_id)

            # Insert constructors and update driver_sessions
            constructor_map = insert_constructors(session)
            update_driver_sessions_with_constructor(session, session_id, driver_map, constructor_map)

            # Insert results data
            insert_results(session, driver_session_map)

            # Insert laps data
            insert_laps_data(session, driver_map, driver_session_map)

            # Insert weather data
            insert_weather_data(session, session_id)

            # Insert telemetry data
            insert_telemetry_data(session, driver_map, driver_session_map)

            # Insert track status data
            insert_track_status(session, session_id)

            # Insert race control messages
            insert_race_control_messages(session, session_id)

    def process_grand_prix_year(year, grand_prix, session_number):
        """
        Handles processing for a specific year, grand prix, and session.

        Args:
        - year (int): The year of the data to process.
        - grand_prix (Union[int, List[int]]): Grand Prix number or list of numbers.
        - session_number (Union[int, List[int]]): Session number or list of numbers.
        """
        if grand_prix:
            # Process specific grand prix or a list of grand prix
            if isinstance(grand_prix, list):
                for gp in grand_prix:
                    process_sessions_for_grand_prix(year, gp, session_number)
            else:
                process_sessions_for_grand_prix(year, grand_prix, session_number)
        else:
            # Process all grand prix for the year
            event_schedule = fastf1.get_event_schedule(year, include_testing=False)
            for gp in range(1, len(event_schedule) + 1):
                process_sessions_for_grand_prix(year, gp, session_number)

    def process_sessions_for_grand_prix(year, grand_prix, session_number):
        """
        Processes sessions for a specific grand prix and session number or all sessions.

        Args:
        - year (int): The year of the data.
        - grand_prix (int): The number of the Grand Prix.
        - session_number (Union[int, List[int]]): Session number or list of session numbers.
        """
        if session_number:
            # Process specific session(s)
            if isinstance(session_number, list):
                for session_num in session_number:
                    session = load_session_data(year, grand_prix, session_num)
                    process_session(session)
            else:
                session = load_session_data(year, grand_prix, session_number)
                process_session(session)
        else:
            # Process all sessions (1 to 5) for the grand prix
            for session_num in range(1, 6):
                session = load_session_data(year, grand_prix, session_num)
                process_session(session)

    # Start timing
    start_time = time.time()

    if isinstance(year, list):
        # Handle case when multiple years are provided
        for y in year:
            process_grand_prix_year(y, grand_prix, session_number)
    else:
        # Handle a single year
        process_grand_prix_year(year, grand_prix, session_number)

    # End timing
    end_time = time.time()

    # Calculate duration
    duration = end_time - start_time
    logging.info(f"Data population complete. Duration: {duration:.2f} seconds.")


if __name__ == "__main__":
    # Built-in
    import sys
    import threading

    year = int(sys.argv[1])
    grand_prix = int(sys.argv[2])
    session_number = int(sys.argv[3])

    def main_thread():
        main(year, grand_prix, session_number)

    thread = threading.Thread(target=main_thread)
    thread.start()

    thread.join()
