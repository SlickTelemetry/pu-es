from typing import Annotated, List

import typer

from app import __version__
from app.app import main as app_main
from app.constants import (
    MAX_GPS,
    MAX_SESSIONS,
    MAX_YEAR,
    MIN_GPS,
    MIN_SESSIONS,
    MIN_YEAR,
)
from app.utils import validate_unique_list_items

cli = typer.Typer(help=f"🏎️  Slick Telemetry data ingestion CLI v{__version__} 🏎️", no_args_is_help=True)


@cli.command(deprecated=True)
def session(
    year: Annotated[int, typer.Argument(min=MIN_YEAR, max=MAX_YEAR, help="Year of the season")],
    gp: Annotated[
        int,
        typer.Argument(min=MIN_GPS, max=MAX_GPS, help="Grand Prix number in the season"),
    ],
    session: Annotated[
        int,
        typer.Argument(min=MIN_SESSIONS, max=MAX_SESSIONS, help="Session number in the weekend"),
    ],
):
    """
    Populate data for a specific session in a weekend in a season.
    """
    app_main(year, gp, session)


@cli.command()
def sessions(
    year: Annotated[int, typer.Argument(min=MIN_YEAR, max=MAX_YEAR, help="Year of the season")],
    gp: Annotated[
        int,
        typer.Argument(min=MIN_GPS, max=MAX_GPS, help="Grand Prix number in the season"),
    ],
    sessions: Annotated[
        List[int],
        typer.Argument(
            min=MIN_SESSIONS,
            max=MAX_SESSIONS,
            help="List of session numbers in the weekend",
            callback=validate_unique_list_items,
        ),
    ],
):
    """
    Populate data for specific sessions in a weekend in a season.
    """
    app_main(year, gp, sessions)


@cli.command(deprecated=True)
def weekend(
    year: Annotated[int, typer.Argument(min=MIN_YEAR, max=MAX_YEAR, help="Year of the season")],
    gp: Annotated[
        int,
        typer.Argument(min=MIN_GPS, max=MAX_GPS, help="Grand Prix number in the season"),
    ],
):
    """
    Populate data for a specific weekend in a season.
    """
    app_main(year, gp)


@cli.command()
def weekends(
    year: Annotated[int, typer.Argument(min=MIN_YEAR, max=MAX_YEAR, help="Year of the season")],
    gps: Annotated[
        List[int],
        typer.Argument(
            min=MIN_GPS,
            max=MAX_GPS,
            help="List of Grand Prix numbers in the season",
            callback=validate_unique_list_items,
        ),
    ],
):
    """
    Populate data for specific weekends in a season.
    """
    app_main(year, gps)


@cli.command(deprecated=True)
def season(
    year: Annotated[int, typer.Argument(min=MIN_YEAR, max=MAX_YEAR, help="Year of the season")],
):
    """
    Populate data for a specific season.
    """
    app_main(year)


@cli.command()
def seasons(
    years: Annotated[
        List[int],
        typer.Argument(
            min=MIN_YEAR,
            max=MAX_YEAR,
            help="List of years of season",
            callback=validate_unique_list_items,
        ),
    ],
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

    # Project
    from app.utils import clean_slate as db_clean_slate

    db_clean_slate()


@cli.command()
def working_state():
    """
    Drop PUES tables and enums and then re-create them.
    """

    # Project
    from app.utils import working_state as db_working_state

    db_working_state()


@cli.command()
def clear_fastf1_cache():
    """
    Clear FastF1 cache.
    """

    # Built-in
    import os
    import shutil

    cache_dir = "fastf1-cache"

    if os.path.exists(cache_dir) and os.path.isdir(cache_dir):
        for filename in os.listdir(cache_dir):
            file_path = os.path.join(cache_dir, filename)
            try:
                if os.path.isfile(file_path) or os.path.islink(file_path):
                    os.unlink(file_path)
                elif os.path.isdir(file_path):
                    shutil.rmtree(file_path)
            except Exception as e:
                typer.echo(f"Failed to delete {file_path}. Reason: {e}")


@cli.command()
def delete_database_volume():
    """
    Delete the `docker/volumes/db/data` directory.
    """

    # Built-in
    import os
    import shutil

    db_volume_dir = "docker/volumes/db/data"

    try:
        if os.path.exists(db_volume_dir) and os.path.isdir(db_volume_dir):
            shutil.rmtree(db_volume_dir)
            typer.echo(f"Deleted {db_volume_dir}")
        else:
            typer.echo(f"{db_volume_dir} does not exist")
    except Exception as e:
        typer.echo(f"Failed to delete {db_volume_dir}. Reason: {e}")


if __name__ == "__main__":
    cli()
