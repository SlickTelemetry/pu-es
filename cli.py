from typing import Annotated

import typer

from app import __version__
from app.main import main as app_main
from app.utils.constants import (
    FASTF1_CACHE_DIR,
    MAX_GPS,
    MAX_SESSIONS,
    MAX_YEAR,
    MIN_GPS,
    MIN_SESSIONS,
    MIN_YEAR,
)
from app.utils.ingest_helpers import insert_event_schedule
from app.utils.utils import delete_directory, validate_unique_list_items

cli = typer.Typer(
    help=f"🏎️  Slick Telemetry data ingestion CLI v{__version__} 🏎️", no_args_is_help=True, rich_markup_mode="rich"
)


@cli.command(no_args_is_help=True)
def sessions(
    year: Annotated[int, typer.Argument(min=MIN_YEAR, max=MAX_YEAR, help="Year of the season")],
    gp: Annotated[
        int,
        typer.Argument(min=MIN_GPS, max=MAX_GPS, help="Grand Prix number in the season"),
    ],
    sessions: Annotated[
        list[int],
        typer.Argument(
            min=MIN_SESSIONS,
            max=MAX_SESSIONS,
            help="List of session numbers in the weekend",
            callback=validate_unique_list_items,
        ),
    ],
    cache_only: Annotated[
        bool,
        typer.Option(
            "--cache-only", "-c", help="Populate FastF1 cache only.", rich_help_panel="Customization and Utils"
        ),
    ] = False,
    force_update: Annotated[
        bool,
        typer.Option(
            "--force-update",
            "-f",
            help="Force update FastF1 cache and database entries.",
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    drop_telemetry_indexes: Annotated[
        bool,
        typer.Option(
            "--drop-telemetry-indexes",
            "-d",
            help=(
                "Drop telemetry, telemetry_sources and telemetry_car_status indexes "
                "(and recreate after ingestion). This option can be enabled for better "
                "ingestion performance."
            ),
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    skip_telemetry_ingestion: Annotated[
        bool,
        typer.Option(
            "--skip-telemetry-ingestion",
            "-s",
            help=("Skip telemetry ingestion."),
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
):
    """
    Populate data for specific sessions in a weekend in a season.
    """

    app_main(
        year,
        gp,
        sessions,
        cache_only=cache_only,
        force_update=force_update,
        drop_telemetry_indexes=drop_telemetry_indexes,
        skip_telemetry_ingestion=skip_telemetry_ingestion,
    )


@cli.command(no_args_is_help=True)
def weekends(
    year: Annotated[int, typer.Argument(min=MIN_YEAR, max=MAX_YEAR, help="Year of the season")],
    gps: Annotated[
        list[int],
        typer.Argument(
            min=MIN_GPS,
            max=MAX_GPS,
            help="List of Grand Prix numbers in the season",
            callback=validate_unique_list_items,
        ),
    ],
    cache_only: Annotated[
        bool,
        typer.Option(
            "--cache-only", "-c", help="Populate FastF1 cache only.", rich_help_panel="Customization and Utils"
        ),
    ] = False,
    force_update: Annotated[
        bool,
        typer.Option(
            "--force-update",
            "-f",
            help="Force update FastF1 cache and database entries.",
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    drop_telemetry_indexes: Annotated[
        bool,
        typer.Option(
            "--drop-telemetry-indexes",
            "-d",
            help=(
                "Drop telemetry, telemetry_sources and telemetry_car_status indexes "
                "(and recreate after ingestion). This option can be enabled for better "
                "ingestion performance."
            ),
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    skip_telemetry_ingestion: Annotated[
        bool,
        typer.Option(
            "--skip-telemetry-ingestion",
            "-s",
            help=("Skip telemetry ingestion."),
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
):
    """
    Populate data for specific weekends in a season.
    """

    app_main(
        year,
        gps,
        cache_only=cache_only,
        force_update=force_update,
        drop_telemetry_indexes=drop_telemetry_indexes,
        skip_telemetry_ingestion=skip_telemetry_ingestion,
    )


@cli.command(no_args_is_help=True)
def seasons(
    years: Annotated[
        list[int],
        typer.Argument(
            min=MIN_YEAR,
            max=MAX_YEAR,
            help="List of years of season",
            callback=validate_unique_list_items,
        ),
    ],
    cache_only: Annotated[
        bool,
        typer.Option(
            "--cache-only", "-c", help="Populate FastF1 cache only", rich_help_panel="Customization and Utils"
        ),
    ] = False,
    force_update: Annotated[
        bool,
        typer.Option(
            "--force-update",
            "-f",
            help="Force update FastF1 cache and database entries.",
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    drop_telemetry_indexes: Annotated[
        bool,
        typer.Option(
            "--drop-telemetry-indexes",
            "-d",
            help=(
                "Drop telemetry, telemetry_sources and telemetry_car_status indexes "
                "(and recreate after ingestion). This option can be enabled for better "
                "ingestion performance."
            ),
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    skip_telemetry_ingestion: Annotated[
        bool,
        typer.Option(
            "--skip-telemetry-ingestion",
            "-s",
            help=("Skip telemetry ingestion."),
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
):
    """
    Populate data for specific seasons.
    """

    app_main(
        years,
        cache_only=cache_only,
        force_update=force_update,
        drop_telemetry_indexes=drop_telemetry_indexes,
        skip_telemetry_ingestion=skip_telemetry_ingestion,
    )


@cli.command()
def event_schedule(
    years: Annotated[
        list[int],
        typer.Argument(
            min=MIN_YEAR,
            max=MAX_YEAR,
            help="List of years of season",
            callback=validate_unique_list_items,
        ),
    ],
):
    """
    Populate event schedule for the given years.
    """

    insert_event_schedule(years=years)


@cli.command(rich_help_panel="Utils and Configs")
def db_clean():
    """
    Drop PUES tables.
    """

    from app.utils.utils import db_clean

    db_clean()


@cli.command(rich_help_panel="Utils and Configs", deprecated=True)
def clean_slate():
    """
    Drop PUES tables. DEPRECATED: Use db_clean instead.
    """

    from app.utils.utils import db_clean

    db_clean()


@cli.command(rich_help_panel="Utils and Configs")
def db_prepare():
    """
    Drop PUES tables and then re-create them.
    """

    from app.utils.utils import db_prepare

    db_prepare()


@cli.command(rich_help_panel="Utils and Configs", deprecated=True)
def working_state():
    """
    Drop PUES tables and then re-create them. DEPRECATED: Use db_prepare instead.
    """

    from app.utils.utils import db_prepare

    db_prepare()


@cli.command(rich_help_panel="Utils and Configs")
def clear_fastf1_cache():
    """
    Clear FastF1 cache.
    """

    delete_directory(FASTF1_CACHE_DIR)


@cli.command(rich_help_panel="Utils and Configs")
def drop_telemetry_indexes():
    """
    Drop telemetry, telemetry_sources and telemetry_car_status indexes.
    """

    from app.utils.utils import drop_telemetry_indexes as db_drop_telemetry_indexes

    db_drop_telemetry_indexes()


@cli.command(rich_help_panel="Utils and Configs")
def create_telemetry_indexes():
    """
    Create telemetry, telemetry_sources and telemetry_car_status indexes.
    """

    from app.utils.utils import create_telemetry_indexes as db_create_telemetry_indexes

    db_create_telemetry_indexes()


@cli.command(rich_help_panel="Utils and Configs")
def setup_hasura():
    """
    Setup Hasura.
    """

    from app.utils.utils import setup_hasura as db_setup_hasura

    db_setup_hasura()


@cli.command(rich_help_panel="Utils and Configs")
def export_hasura_metadata():
    """
    Export Hasura metadata in docker/hasura_metadata.json.
    """

    from app.utils.utils import export_hasura_metadata as db_export_hasura_metadata

    db_export_hasura_metadata()


if __name__ == "__main__":
    cli()
