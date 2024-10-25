# Built-in
from enum import Enum
from typing import Optional

# External
from pydantic import BaseModel, Field


# 1. Enum Types
class EventFormatChoices(str, Enum):
    conventional = "conventional"
    sprint_shootout = "sprint_shootout"
    sprint_qualifying = "sprint_qualifying"
    testing = "testing"


class TyreCompounds(str, Enum):
    hypersoft = "hypersoft"
    ultrasoft = "ultrasoft"
    supersoft = "supersoft"
    soft = "soft"
    medium = "medium"
    hard = "hard"
    intermediate = "intermediate"
    wet = "wet"
    unknown = "unknown"


class SessionNameChoices(str, Enum):
    practice1 = "Practice 1"
    practice2 = "Practice 2"
    practice3 = "Practice 3"
    qualifying = "Qualifying"
    sprint_shootout = "Sprint Shootout"
    sprint_qualifying = "Sprint Qualifying"
    sprint = "Sprint"
    race = "Race"
    test_session = "Test Session"


class RaceControlMessagesCategories(str, Enum):
    other = "Other"
    flag = "Flag"
    drs = "Drs"
    car_event = "CarEvent"
    safety_car = "SafetyCar"


class RaceControlMessagesFlags(str, Enum):
    green = "GREEN"
    red = "RED"
    yellow = "YELLOW"
    blue = "BLUE"
    black_and_white = "BLACK AND WHITE"
    double_yellow = "DOUBLE YELLOW"
    clear = "CLEAR"
    chequered = "CHEQUERED"


class RaceControlMessagesScopes(str, Enum):
    track = "Track"
    sector = "Sector"
    driver = "Driver"


class TelemetrySources(str, Enum):
    car = "car"
    pos = "pos"
    interpolation = "interpolation"


class TelemetryCarStatus(str, Enum):
    on_track = "OnTrack"
    off_track = "OffTrack"


# 2. Base Models


class Event(BaseModel):
    id: str
    round_number: int = Field(..., description="All test sessions = 0")
    country: str
    location: str
    official_name: str
    name: str
    date: str
    year: int
    format: EventFormatChoices
    f1_api_support: bool


class Circuit(BaseModel):
    id: str
    f1_key: int
    name: str
    country: str
    location: str


class Driver(BaseModel):
    id: str
    number: str
    broadcast_name: str
    full_name: str
    abbreviation: str
    ergast_id: str
    first_name: str
    last_name: str
    headshot_url: str
    country_code: str
    date_of_birth: Optional[str]
    nationality: Optional[str]


class Constructor(BaseModel):
    id: str
    name: str
    color: str
    ergast_id: str
    start_year: Optional[str]
    engine: Optional[str]
    nationality: Optional[str]


# 3. Dependent Tables


class Session(BaseModel):
    id: str
    date: str
    name: SessionNameChoices
    scheduled_start_time: str
    scheduled_start_time_utc: str
    scheduled_laps: int
    start_time: Optional[str]
    total_laps: Optional[int]
    event_id: str
    circuit_id: str


class DriverSession(BaseModel):
    id: str
    driver_id: str
    session_id: str
    constructor_id: Optional[str]


class Result(BaseModel):
    id: str
    finishing_position: Optional[int] = Field(
        ..., description="The driver's finishing position (applicable for Race, Qualifying, Sprint Shootout, etc.)"
    )
    classified_position: str = Field(..., description="An integer or one of ['R', 'D', 'E', 'W', 'F', 'N']")
    grid_position: Optional[int]
    q1_time: Optional[int]
    q2_time: Optional[int]
    q3_time: Optional[int]
    total_race_time: Optional[int]
    status: str
    points: Optional[float]
    driver_session_id: str


class Lap(BaseModel):
    id: str
    session_time: int
    lap_time: Optional[int]
    lap_number: int
    stint: int
    pitout_time: Optional[int]
    pitin_time: Optional[int]
    sector1: Optional[int]
    sector2: Optional[int]
    sector3: Optional[int]
    sector1_ts: Optional[int]
    sector2_ts: Optional[int]
    sector3_ts: Optional[int]
    speed_trap_sector1: Optional[float]
    speed_trap_sector2: Optional[float]
    speed_trap_fastest_lap: Optional[float]
    speed_trap_straight: Optional[float]
    is_personal_best: bool
    compound: Optional[TyreCompounds]
    tyre_life: Optional[int]
    fresh_tyre: Optional[bool]
    is_accurate: bool
    driver_session_id: str


class Telemetry(BaseModel):
    id: str
    date: str
    session_time: int
    time: int
    source: TelemetrySources
    driver_ahead: Optional[str]
    distance_to_driver_ahead: Optional[float]
    distance: float
    relative_distance: Optional[float]
    x: float
    y: float
    z: float
    status: TelemetryCarStatus
    speed: float
    drs: int
    rpm: int
    gear: int
    throttle: float
    brake: bool
    driver_session_id: str


class TrackStatus(BaseModel):
    id: str
    session_time: int
    status: str
    message: str
    session_id: str


class RaceControlMessage(BaseModel):
    id: str
    time: str
    category: RaceControlMessagesCategories
    message: str
    status: Optional[str]
    flag: Optional[RaceControlMessagesFlags]
    scope: Optional[RaceControlMessagesScopes]
    sector: Optional[float]
    racing_number: Optional[str]
    session_id: str


class Weather(BaseModel):
    id: str
    session_time: int
    humidity: float
    track_temperature: float
    air_temperature: float
    pressure: float
    rainfall: bool
    wind_direction: int
    wind_speed: float
    session_id: str


class DriverStanding(BaseModel):
    id: str
    position: int
    position_text: str
    points: float
    wins: int
    season: int
    driver_id: str


class ConstructorStanding(BaseModel):
    id: str
    position: int
    position_text: str
    points: float
    wins: int
    season: int
    constructor_id: str
