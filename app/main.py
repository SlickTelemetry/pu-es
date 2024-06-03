# Built-in

# External
import fastf1
from pydantic import BaseModel
from supabase import Client, create_client


class Event(BaseModel):
    round_number: int
    country: str
    location: str
    official_name: str
    date: str
    name: str
    format: str
    f1_api_support: bool


url: str = "http://localhost:8000"
key: str = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyAgCiAgICAicm9sZSI6ICJhbm9uIiwKICAgICJpc3MiOiAic3VwYWJhc2UtZGVtbyIsCiAgICAiaWF0IjogMTY0MTc2OTIwMCwKICAgICJleHAiOiAxNzk5NTM1NjAwCn0.dc_X5iR_VP_qT0zsiyj_I_OZ2T9FtRU2BBNWN8Bu4GE"
)
supabase: Client = create_client(url, key)

schedule = fastf1.get_event(year=2021, gp="Monaco")

data = Event.model_validate(
    {
        "round_number": schedule["RoundNumber"],
        "country": schedule["Country"],
        "location": schedule["Location"],
        "official_name": schedule["OfficialEventName"],
        "name": schedule["EventName"],
        "date": schedule["EventDate"].strftime("%Y-%m-%d %H:%M:%S"),
        "format": schedule["EventFormat"],
        "f1_api_support": schedule["F1ApiSupport"],
    }
)

result, count = supabase.table("events").insert(data.model_dump()).execute()

session = fastf1.get_session(year=2021, gp="Monaco", identifier="Race")
session.load(
    laps=False,
    telemetry=False,
    weather=False,
    messages=False,
)
print(session)
print(session.session_info)
