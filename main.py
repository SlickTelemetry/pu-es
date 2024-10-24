# Built-in
from typing import Annotated, List

# External
import typer

# Project
from app.app import main as app_main
from app.utils import clean_slate as db_clean_slate
from app.utils import working_state as db_working_slate


cli = typer.Typer(help="🏎️  Slick Telemetry data ingestion CLI 🏎️", no_args_is_help=True)


@cli.command()
def session(
    year: Annotated[int, typer.Argument(min=2023, max=2024, help="Year of the season")],
    gp: Annotated[int, typer.Argument(min=1, max=24, help="Grand Prix number in the season")],
    session: Annotated[int, typer.Argument(min=1, max=5, help="Session number in the weekend")],
):
    """
    Populate data for a specific session in a weekend in a season.
    """
    app_main(year, gp, session)


@cli.command()
def sessions(
    year: Annotated[int, typer.Argument(min=2023, max=2024, help="Year of the season")],
    gp: Annotated[int, typer.Argument(min=1, max=24, help="Grand Prix number in the season")],
    sessions: Annotated[List[int], typer.Argument(min=1, max=5, help="List of session numbers in the weekend")],
):
    """
    Populate data for specific sessions in a weekend in a season.
    """
    app_main(year, gp, sessions)


@cli.command()
def weekend(
    year: Annotated[int, typer.Argument(min=2023, max=2024, help="Year of the season")],
    gp: Annotated[int, typer.Argument(min=1, max=24, help="Grand Prix number in the season")],
):
    """
    Populate data for a specific weekend in a season.
    """
    app_main(year, gp)


@cli.command()
def weekends(
    year: Annotated[int, typer.Argument(min=2023, max=2024, help="Year of the season")],
    gps: Annotated[List[int], typer.Argument(min=1, max=24, help="List of Grand Prix numbers in the season")],
):
    """
    Populate data for specific weekends in a season.
    """
    app_main(year, gps)


@cli.command()
def season(
    year: Annotated[int, typer.Argument(min=2023, max=2024, help="Year of the season")],
):
    """
    Populate data for a specific season.
    """
    app_main(year)


@cli.command()
def seasons(
    years: Annotated[List[int], typer.Argument(min=2023, max=2024, help="List of years of season")],
):
    """
    Populate data for specific seasons.
    """
    app_main(years)


@cli.command()
def clean_slate():
    """
    Drop PUES tables and enums.
    """
    db_clean_slate()


@cli.command()
def working_state():
    """
    Drop PUES tables and enums and then re-create them.
    """
    db_working_slate()


if __name__ == "__main__":
    cli()
