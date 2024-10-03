# Built-in
from typing import Annotated

# External
import typer

# Project
from app.app import main as app_main


cli = typer.Typer(help="🏎️  Slick Telemetry data ingestion CLI 🏎️", no_args_is_help=True)


@cli.command()
def session(
    year: Annotated[int, typer.Argument(min=2023, max=2024, help="Year of the season")],
    gp: Annotated[int, typer.Argument(min=1, max=24, help="Grand Prix number of the season")],
    session: Annotated[int, typer.Argument(min=1, max=5, help="Session number of the weekend")],
):
    """
    Populate data for a specific session in a weekend in a season.
    """
    app_main(year, gp, session)


@cli.command()
def weekend(
    year: Annotated[int, typer.Argument(min=2023, max=2024, help="Year of the season")],
    gp: Annotated[int, typer.Argument(min=1, max=24, help="Grand Prix number of the season")],
):
    """
    Populate data for a specific weekend in a season.
    """
    app_main(year, gp)


@cli.command()
def season(
    year: Annotated[int, typer.Argument(min=2023, max=2024, help="Year of the season")],
):
    """
    Populate data for a specific season.
    """
    app_main(year)


if __name__ == "__main__":
    cli()
