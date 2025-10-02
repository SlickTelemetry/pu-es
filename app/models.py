from datetime import datetime
from typing import Optional, Tuple

from pydantic import BaseModel, Field, Json

# 1. Base Models


class Event(BaseModel):
    id: str
    round_number: int = Field(..., description="All test sessions = 0")
    country: str
    location: str
    official_name: str
    name: str
    date: str
    year: int
    format: str
    f1_api_support: bool


class Circuit(BaseModel):
    id: str
    f1_key: int
    name: str
    country: str
    location: str
    latitude: Optional[float]
    longitude: Optional[float]
    year: int
    circuit_details: Optional[Json]


class Driver(BaseModel):
    id: str
    number: str
    broadcast_name: Optional[str]
    full_name: str
    abbreviation: Optional[str]
    ergast_id: Optional[str]
    first_name: str
    last_name: str
    headshot_url: Optional[str]
    country_code: Optional[str]
    date_of_birth: Optional[str]
    nationality: Optional[str]
    year: int

    def to_merge_values(self) -> Tuple:
        """
        Returns values in the correct order for the MERGE SQL statement.
        """

        return (
            self.id,
            self.number,
            self.broadcast_name,
            self.full_name,
            self.abbreviation,
            self.ergast_id,
            self.first_name,
            self.last_name,
            self.headshot_url,
            self.country_code,
            self.date_of_birth,
            self.nationality,
            self.year,
        )


class Constructor(BaseModel):
    id: str
    name: str
    color: str
    ergast_id: str
    start_year: Optional[str]
    engine: Optional[str]
    nationality: Optional[str]
    year: int


# 2. Dependent Tables


class Session(BaseModel):
    id: str
    date: str
    name: str
    scheduled_start_time: str
    scheduled_start_time_utc: str
    start_time: Optional[float]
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
        ...,
        description="The driver's finishing position (applicable for Race, Qualifying, Sprint Shootout, etc.)",
    )
    classified_position: str = Field(..., description="An integer or one of ['R', 'D', 'E', 'W', 'F', 'N']")
    grid_position: Optional[int]
    q1_time: Optional[int]
    q2_time: Optional[int]
    q3_time: Optional[int]
    total_race_time: Optional[int]
    status: str
    points: Optional[float]
    laps: Optional[float]
    driver_session_id: str


class Lap(BaseModel):
    id: str
    session_time: int
    lap_time: Optional[int]
    lap_number: int
    stint: Optional[int]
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
    compound: Optional[str]
    tyre_life: Optional[int]
    fresh_tyre: Optional[bool]
    lap_start_time: Optional[int]
    lap_start_date: Optional[str]
    track_status: Optional[str]
    position: Optional[float]
    deleted: bool
    deleted_reason: Optional[str]
    fastf1_generated: bool
    is_accurate: bool
    driver_session_id: str


class Telemetry(BaseModel):
    id: str
    date: str
    session_time: int
    time: int
    source: Optional[str]
    driver_ahead: Optional[str]
    distance_to_driver_ahead: Optional[float]
    distance: float
    relative_distance: Optional[float]
    x: float
    y: float
    z: float
    status: str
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
    category: str
    message: str
    status: Optional[str]
    flag: Optional[str]
    scope: Optional[str]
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
    position: Optional[int]
    position_text: str
    points: float
    wins: int
    season: int
    round: int
    driver_id: str
    driver_full_name: str


class ConstructorStanding(BaseModel):
    id: str
    position: Optional[int]
    position_text: str
    points: float
    wins: int
    season: int
    round: int
    constructor_id: str


class Schedule(BaseModel):
    id: str
    round_number: int
    year: int
    country: str
    location: str
    official_event_name: str
    event_name: str
    event_date: str
    event_format: str
    session1: Optional[str]
    session1_date: Optional[str]
    session1_date_utc: Optional[str]
    session2: Optional[str]
    session2_date: Optional[str]
    session2_date_utc: Optional[str]
    session3: Optional[str]
    session3_date: Optional[str]
    session3_date_utc: Optional[str]
    session4: Optional[str]
    session4_date: Optional[str]
    session4_date_utc: Optional[str]
    session5: Optional[str]
    session5_date: Optional[str]
    session5_date_utc: Optional[str]
    f1_api_support: bool
    latitude: Optional[float]
    longitude: Optional[float]


# FIA Documents Models


class FiaDocument(BaseModel):
    id: str
    title: str
    url: Optional[str]
    publish_time: Optional[datetime]
    event_name: Optional[str]
    year: int
    file_path: Optional[str] = None
    downloaded: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
