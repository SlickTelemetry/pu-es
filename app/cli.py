import re
from typing import Annotated, Optional

import typer

from app import __version__
from app.main import main as app_main
from app.utils.constants import (
    DEFAULT_LOG_LEVEL,
    MAX_GPS,
    MAX_SESSIONS,
    MAX_YEAR,
    MIN_GPS,
    MIN_SESSIONS,
    MIN_YEAR,
    VALID_LOG_LEVELS,
)
from app.utils.fia_docs.main import (
    download_fia_documents,
    ingest_fia_documents_to_db,
    scrape_fia_documents,
    start_polling,
)
from app.utils.ingest_helpers import insert_event_schedule
from app.utils.logging_config import configure_logging
from app.utils.utils import delete_fastf1_cache


def _parse_list_and_range_input(
    list_str: Optional[str],
    range_str: Optional[str],
    name: str,
    min_val: int,
    max_val: int,
) -> list[int]:
    if list_str and range_str:
        raise typer.BadParameter(f"Cannot provide both --{name.lower()} and --{name.lower()}-range.")
    if not list_str and not range_str:
        raise typer.BadParameter(f"Internal error: No {name.lower()} input provided to helper.")

    numbers: list[int]
    if range_str:
        match = re.match(r"^(\d+)-(\d+)$", range_str)
        if not match:
            raise typer.BadParameter(f"{name} range must be in the format 'a-b' (e.g., '{min_val}-{max_val}').")
        start, end = int(match.group(1)), int(match.group(2))
        if not (min_val <= start <= max_val and min_val <= end <= max_val and start <= end):
            raise typer.BadParameter(
                f"{name} values must be between {min_val} and {max_val}, and start must be less than or equal to end."
            )
        numbers = list(range(start, end + 1))
    elif list_str:  # Added elif to explicitly check list_str is not None
        try:
            numbers = [int(x) for x in list_str.split()]
        except ValueError:
            raise typer.BadParameter(f"{name} list must be space-separated integers (e.g., '{min_val} {min_val + 1}').")

        for num in numbers:
            if not (min_val <= num <= max_val):
                raise typer.BadParameter(f"Individual {name} numbers must be between {min_val} and {max_val}.")
        numbers = list(set(numbers))
    else:
        # This case should logically be unreachable due to the initial checks
        raise typer.BadParameter(f"Internal error: Unhandled {name.lower()} input combination.")

    return numbers


def _validate_event_schedule_year_inputs(
    years_list_str: Optional[str],
    years_range: Optional[str],
    all_years: bool = False,
) -> list[int]:
    if all_years and (years_list_str or years_range):
        raise typer.BadParameter("Cannot provide --all with --years or --years-range.")
    if not years_list_str and not years_range and not all_years:
        raise typer.BadParameter("Either --years, --years-range, or --all must be provided.")

    years_numbers: list[int]
    if all_years:
        years_numbers = list(range(MIN_YEAR, MAX_YEAR + 1))
    else:
        years_numbers = _parse_list_and_range_input(years_list_str, years_range, "Year", MIN_YEAR, MAX_YEAR)

    return years_numbers


def _apply_log_level(log_level: str) -> None:
    level = log_level.upper()
    if level not in VALID_LOG_LEVELS:
        raise typer.BadParameter(f"Log level must be one of: {', '.join(VALID_LOG_LEVELS)}")
    configure_logging(level)


cli = typer.Typer(
    help=f"🏎️  Slick Telemetry data ingestion CLI v{__version__} 🏎️",
    no_args_is_help=True,
    rich_markup_mode="rich",
)

# region Data Ingestion


@cli.command(rich_help_panel="Data Ingestion", no_args_is_help=True)
def sessions(
    year: Annotated[int, typer.Argument(min=MIN_YEAR, max=MAX_YEAR, help="Year of the season")],
    gp: Annotated[
        int,
        typer.Argument(min=MIN_GPS, max=MAX_GPS, help="Grand Prix number in the season"),
    ],
    sessions_list_str: Annotated[
        Optional[str],
        typer.Option(
            "--sessions",
            "-i",
            help="Space-separated list of session numbers in the weekend (e.g., '1 2 3')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    sessions_range: Annotated[
        Optional[str],
        typer.Option(
            "--sessions-range",
            "-r",
            help="Range of session numbers in the weekend (e.g., '1-5')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    cache_only: Annotated[
        bool,
        typer.Option(
            "--cache-only",
            "-c",
            help="Populate FastF1 cache only. Cannot be used with --no-cache (-n)",
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    no_cache: Annotated[
        bool,
        typer.Option(
            "--no-cache",
            "-n",
            help="Do not populate FastF1 cache. Cannot be used with --cache-only (-c)",
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    force_update_database: Annotated[
        bool,
        typer.Option(
            "--force-update-database",
            "-f",
            help="Force update database entries.",
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    force_update_fastf1_cache: Annotated[
        bool,
        typer.Option(
            "--force-update-fastf1-cache",
            "-g",
            help="Force update FastF1 cache only.",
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
    use_telemetry_binning: Annotated[
        bool,
        typer.Option(
            "--use-telemetry-binning",
            "-b",
            help=("Use telemetry binning for ingestion. Does nothing if telemetry ingestion is skipped."),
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
    use_optimized_telemetry: Annotated[
        bool,
        typer.Option(
            "--use-optimized-telemetry",
            "-o",
            help=(
                "Use optimized telemetry ingestion (COPY-based). "
                "Does nothing if telemetry ingestion is skipped."
            ),
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    use_streaming_telemetry: Annotated[
        bool,
        typer.Option(
            "--use-streaming-telemetry",
            "-t",
            help=(
                "Use streaming telemetry ingestion (COPY-based). "
                "Does nothing if telemetry ingestion is skipped."
            ),
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Populate data for specific sessions in a weekend in a season."""

    _apply_log_level(log_level)

    if no_cache and cache_only:
        raise typer.BadParameter("Cannot use --no-cache (-n) and --cache-only (-c) together.")

    session_numbers = _parse_list_and_range_input(
        sessions_list_str, sessions_range, "Session", MIN_SESSIONS, MAX_SESSIONS
    )

    app_main(
        year,
        gp,
        session_numbers,
        cache_only=cache_only,
        no_cache=no_cache,
        force_update_database=force_update_database,
        force_update_fastf1_cache=force_update_fastf1_cache,
        drop_telemetry_indexes=drop_telemetry_indexes,
        use_telemetry_binning=use_telemetry_binning,
        skip_telemetry_ingestion=skip_telemetry_ingestion,
        use_optimized_telemetry=use_optimized_telemetry,
        use_streaming_telemetry=use_streaming_telemetry,
    )


@cli.command(rich_help_panel="Data Ingestion", no_args_is_help=True)
def weekends(
    year: Annotated[int, typer.Argument(min=MIN_YEAR, max=MAX_YEAR, help="Year of the season")],
    gps_list_str: Annotated[
        Optional[str],
        typer.Option(
            "--gps",
            "-i",
            help="Space-separated list of Grand Prix numbers in the season (e.g., '1 2 3')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    gps_range: Annotated[
        Optional[str],
        typer.Option(
            "--gps-range",
            "-r",
            help="Range of Grand Prix numbers in the season (e.g., '1-5')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    cache_only: Annotated[
        bool,
        typer.Option(
            "--cache-only",
            "-c",
            help="Populate FastF1 cache only. Cannot be used with --no-cache (-n)",
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    no_cache: Annotated[
        bool,
        typer.Option(
            "--no-cache",
            "-n",
            help="Do not populate FastF1 cache. Cannot be used with --cache-only (-c)",
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    force_update_database: Annotated[
        bool,
        typer.Option(
            "--force-update-database",
            "-f",
            help="Force update database entries.",
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    force_update_fastf1_cache: Annotated[
        bool,
        typer.Option(
            "--force-update-fastf1-cache",
            "-g",
            help="Force update FastF1 cache only.",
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
    use_telemetry_binning: Annotated[
        bool,
        typer.Option(
            "--use-telemetry-binning",
            "-b",
            help=("Use telemetry binning for ingestion. Does nothing if telemetry ingestion is skipped."),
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
    use_optimized_telemetry: Annotated[
        bool,
        typer.Option(
            "--use-optimized-telemetry",
            "-o",
            help=(
                "Use optimized telemetry ingestion (COPY-based). "
                "Does nothing if telemetry ingestion is skipped."
            ),
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    use_streaming_telemetry: Annotated[
        bool,
        typer.Option(
            "--use-streaming-telemetry",
            "-t",
            help=(
                "Use streaming telemetry ingestion (COPY-based). "
                "Does nothing if telemetry ingestion is skipped."
            ),
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Populate data for specific weekends in a season."""

    _apply_log_level(log_level)

    if no_cache and cache_only:
        raise typer.BadParameter("Cannot use --no-cache (-n) and --cache-only (-c) together.")

    gps_numbers = _parse_list_and_range_input(gps_list_str, gps_range, "GPS", MIN_GPS, MAX_GPS)

    app_main(
        year,
        gps_numbers,
        cache_only=cache_only,
        no_cache=no_cache,
        force_update_database=force_update_database,
        force_update_fastf1_cache=force_update_fastf1_cache,
        drop_telemetry_indexes=drop_telemetry_indexes,
        use_telemetry_binning=use_telemetry_binning,
        skip_telemetry_ingestion=skip_telemetry_ingestion,
        use_optimized_telemetry=use_optimized_telemetry,
        use_streaming_telemetry=use_streaming_telemetry,
    )


@cli.command(rich_help_panel="Data Ingestion", no_args_is_help=True)
def seasons(
    years_list_str: Annotated[
        Optional[str],
        typer.Option(
            "--years",
            "-i",
            help="Space-separated list of years of season (e.g., '2020 2021')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    years_range: Annotated[
        Optional[str],
        typer.Option(
            "--years-range",
            "-r",
            help="Range of years of season (e.g., '2020-2022')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    cache_only: Annotated[
        bool,
        typer.Option(
            "--cache-only",
            "-c",
            help="Populate FastF1 cache only. Cannot be used with --no-cache (-n)",
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    no_cache: Annotated[
        bool,
        typer.Option(
            "--no-cache",
            "-n",
            help="Do not populate FastF1 cache. Cannot be used with --cache-only (-c)",
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    force_update_database: Annotated[
        bool,
        typer.Option(
            "--force-update-database",
            "-f",
            help="Force update database entries.",
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    force_update_fastf1_cache: Annotated[
        bool,
        typer.Option(
            "--force-update-fastf1-cache",
            "-g",
            help="Force update FastF1 cache only.",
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
    use_telemetry_binning: Annotated[
        bool,
        typer.Option(
            "--use-telemetry-binning",
            "-b",
            help=("Use telemetry binning for ingestion. Does nothing if telemetry ingestion is skipped."),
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
    use_optimized_telemetry: Annotated[
        bool,
        typer.Option(
            "--use-optimized-telemetry",
            "-o",
            help=(
                "Use optimized telemetry ingestion (COPY-based). "
                "Does nothing if telemetry ingestion is skipped."
            ),
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    use_streaming_telemetry: Annotated[
        bool,
        typer.Option(
            "--use-streaming-telemetry",
            "-t",
            help=(
                "Use streaming telemetry ingestion (COPY-based). "
                "Does nothing if telemetry ingestion is skipped."
            ),
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Populate data for specific seasons."""

    _apply_log_level(log_level)

    if no_cache and cache_only:
        raise typer.BadParameter("Cannot use --no-cache (-n) and --cache-only (-c) together.")

    years_to_ingest = _parse_list_and_range_input(years_list_str, years_range, "Year", MIN_YEAR, MAX_YEAR)

    app_main(
        years_to_ingest,
        cache_only=cache_only,
        no_cache=no_cache,
        force_update_database=force_update_database,
        force_update_fastf1_cache=force_update_fastf1_cache,
        drop_telemetry_indexes=drop_telemetry_indexes,
        use_telemetry_binning=use_telemetry_binning,
        skip_telemetry_ingestion=skip_telemetry_ingestion,
        use_optimized_telemetry=use_optimized_telemetry,
        use_streaming_telemetry=use_streaming_telemetry,
    )


@cli.command(rich_help_panel="Data Ingestion", no_args_is_help=True)
def event_schedule(
    years_list_str: Annotated[
        Optional[str],
        typer.Option(
            "--years",
            "-i",
            help="Space-separated list of years of season (e.g., '2020 2021')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    years_range: Annotated[
        Optional[str],
        typer.Option(
            "--years-range",
            "-r",
            help="Range of years of season (e.g., '2020-2022')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    all_years: Annotated[bool, typer.Option("--all", "-a", help="Populate all years")] = False,
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Populate event schedule for the given years."""

    _apply_log_level(log_level)

    years_to_insert = _validate_event_schedule_year_inputs(years_list_str, years_range, all_years)

    insert_event_schedule(years=years_to_insert, all=all_years)


# endregion Data Ingestion

# region Utils and Configs


@cli.command(rich_help_panel="Utils and Configs")
def db_clean(
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Drop PUES tables."""

    _apply_log_level(log_level)

    from app.utils.utils import db_clean

    result = typer.confirm("Are you sure you want to clean the database?", abort=True)
    if result:
        db_clean()


@cli.command(rich_help_panel="Utils and Configs")
def db_prepare(
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Drop PUES tables and then re-create them."""

    _apply_log_level(log_level)

    from app.utils.utils import db_prepare

    result = typer.confirm("Are you sure you want to prepare the database?", abort=True)
    if result:
        db_prepare()


@cli.command(rich_help_panel="Utils and Configs", no_args_is_help=True)
def delete_telemetry(
    year: Annotated[int, typer.Argument(min=MIN_YEAR, max=MAX_YEAR, help="Year of the season")],
    log_level: Annotated[
        str, typer.Option("--log_level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Delete telemetry data for a specific year."""

    _apply_log_level(log_level)

    from app.utils.ingest_helpers import delete_telemetry_data_for_year

    result = typer.confirm(f"Are you sure you want to delete all telemetry data for {year}?", abort=True)
    if result:
        delete_telemetry_data_for_year(year)


@cli.command(rich_help_panel="Utils and Configs")
def db_size(
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Show database size."""

    _apply_log_level(log_level)

    from app.utils.utils import db_size

    db_size()


@cli.command(rich_help_panel="Utils and Configs")
def clear_fastf1_cache(
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Clear FastF1 cache."""

    _apply_log_level(log_level)

    result = typer.confirm("Are you sure you want to clear the FastF1 cache?", abort=True)
    if result:
        delete_fastf1_cache()


@cli.command(rich_help_panel="Utils and Configs")
def drop_telemetry_indexes(
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Drop telemetry, telemetry_sources and telemetry_car_status indexes."""

    _apply_log_level(log_level)

    from app.utils.utils import drop_telemetry_indexes as db_drop_telemetry_indexes

    result = typer.confirm("Are you sure you want to drop the telemetry indexes?", abort=True)
    if result:
        db_drop_telemetry_indexes()


@cli.command(rich_help_panel="Utils and Configs")
def create_telemetry_indexes(
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Create telemetry, telemetry_sources and telemetry_car_status indexes."""

    _apply_log_level(log_level)

    from app.utils.utils import create_telemetry_indexes as db_create_telemetry_indexes

    result = typer.confirm("Are you sure you want to create the telemetry indexes?", abort=True)
    if result:
        db_create_telemetry_indexes()


@cli.command(rich_help_panel="Utils and Configs")
def setup_hasura(
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Setup Hasura from JSON file."""

    _apply_log_level(log_level)

    from app.utils.utils import setup_hasura as db_setup_hasura

    result = typer.confirm("Are you sure you want to setup Hasura?", abort=True)
    if result:
        db_setup_hasura()


@cli.command(rich_help_panel="Utils and Configs")
def export_hasura_metadata(
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Export Hasura metadata to JSON file."""

    _apply_log_level(log_level)

    from app.utils.utils import export_hasura_metadata as db_export_hasura_metadata

    result = typer.confirm("Are you sure you want to export the Hasura metadata?", abort=True)
    if result:
        db_export_hasura_metadata()


@cli.command(rich_help_panel="Utils and Configs", no_args_is_help=True)
def custom_jolpica_cache_standings(
    years_list_str: Annotated[
        Optional[str],
        typer.Option(
            "--years",
            "-i",
            help="Space-separated list of years of season (e.g., '2020 2021')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    years_range: Annotated[
        Optional[str],
        typer.Option(
            "--years-range",
            "-r",
            help="Range of years of season (e.g., '2020-2022')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    all_years: Annotated[bool, typer.Option("--all", "-a", help="Populate all years")] = False,
    rounds_list_str: Annotated[
        Optional[str],
        typer.Option(
            "--rounds",
            "-ii",
            help="Space-separated list of rounds (e.g., '1 2 3'). Only valid when exactly one year is provided.",
            rich_help_panel="Input Options",
        ),
    ] = None,
    rounds_range: Annotated[
        Optional[str],
        typer.Option(
            "--rounds-range",
            "-rr",
            help="Range of rounds (e.g., '1-5'). Only valid when exactly one year is provided.",
            rich_help_panel="Input Options",
        ),
    ] = None,
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Generate custom Jolpica standings cache for the given years and optionally specific rounds."""

    _apply_log_level(log_level)

    years_to_process = _validate_event_schedule_year_inputs(years_list_str, years_range, all_years)

    # Validate rounds input
    rounds_to_process = None
    if rounds_list_str or rounds_range:
        if len(years_to_process) > 1:
            raise typer.BadParameter("Cannot specify rounds when multiple years are provided.")
        if rounds_list_str and rounds_range:
            raise typer.BadParameter("Cannot provide both --rounds and --rounds-range.")
        if not rounds_list_str and not rounds_range:
            raise typer.BadParameter("Internal error: No rounds input provided to helper.")

        if rounds_range:
            rounds_to_process = _parse_list_and_range_input(None, rounds_range, "Round", MIN_GPS, MAX_GPS)
        elif rounds_list_str:
            # Handle both comma and space separation for rounds
            rounds_list_str = rounds_list_str.replace(",", " ")
            rounds_to_process = _parse_list_and_range_input(rounds_list_str, None, "Round", MIN_GPS, MAX_GPS)

    from app.utils.utils import custom_jolpica_cache_standings

    result = typer.confirm("Are you sure you want to generate the custom Jolpica standings cache?", abort=True)
    if result:
        custom_jolpica_cache_standings(years_to_process, rounds_to_process)


@cli.command(rich_help_panel="Utils and Configs", no_args_is_help=True)
def custom_jolpica_cache_laps(
    years_list_str: Annotated[
        Optional[str],
        typer.Option(
            "--years",
            "-i",
            help="Space-separated list of years of season (e.g., '2020 2021')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    years_range: Annotated[
        Optional[str],
        typer.Option(
            "--years-range",
            "-r",
            help="Range of years of season (e.g., '2020-2022')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    all_years: Annotated[bool, typer.Option("--all", "-a", help="Populate all years")] = False,
    rounds_list_str: Annotated[
        Optional[str],
        typer.Option(
            "--rounds",
            "-ii",
            help="Space-separated list of rounds (e.g., '1 2 3'). Only valid when exactly one year is provided.",
            rich_help_panel="Input Options",
        ),
    ] = None,
    rounds_range: Annotated[
        Optional[str],
        typer.Option(
            "--rounds-range",
            "-rr",
            help="Range of rounds (e.g., '1-5'). Only valid when exactly one year is provided.",
            rich_help_panel="Input Options",
        ),
    ] = None,
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Generate custom Jolpica laps cache for the given years and optionally specific rounds."""

    _apply_log_level(log_level)

    years_to_process = _validate_event_schedule_year_inputs(years_list_str, years_range, all_years)

    # Validate rounds input
    rounds_to_process = None
    if rounds_list_str or rounds_range:
        if len(years_to_process) > 1:
            raise typer.BadParameter("Cannot specify rounds when multiple years are provided.")
        if rounds_list_str and rounds_range:
            raise typer.BadParameter("Cannot provide both --rounds and --rounds-range.")
        if not rounds_list_str and not rounds_range:
            raise typer.BadParameter("Internal error: No rounds input provided to helper.")

        if rounds_range:
            rounds_to_process = _parse_list_and_range_input(None, rounds_range, "Round", MIN_GPS, MAX_GPS)
        elif rounds_list_str:
            # Handle both comma and space separation for rounds
            rounds_list_str = rounds_list_str.replace(",", " ")
            rounds_to_process = _parse_list_and_range_input(rounds_list_str, None, "Round", MIN_GPS, MAX_GPS)

    from app.utils.utils import custom_jolpica_cache_laps

    result = typer.confirm("Are you sure you want to generate the custom Jolpica laps cache?", abort=True)
    if result:
        custom_jolpica_cache_laps(years_to_process, rounds_to_process)


# endregion Utils and Configs

# region FIA Documents


@cli.command(rich_help_panel="FIA Documents", no_args_is_help=True)
def fia_scrape(
    years_list_str: Annotated[
        Optional[str],
        typer.Option(
            "--years",
            "-i",
            help="Space-separated list of years to scrape (e.g., '2020 2021')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    years_range: Annotated[
        Optional[str],
        typer.Option(
            "--years-range",
            "-r",
            help="Range of years to scrape (e.g., '2020-2022')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Scrape FIA documents for the specified years and save to JSON cache."""

    _apply_log_level(log_level)

    years_to_scrape = _parse_list_and_range_input(years_list_str, years_range, "Year", MIN_YEAR, MAX_YEAR)
    scrape_fia_documents(years_to_scrape)


@cli.command(rich_help_panel="FIA Documents", no_args_is_help=True)
def fia_download(
    years_list_str: Annotated[
        Optional[str],
        typer.Option(
            "--years",
            "-i",
            help="Space-separated list of years to download (e.g., '2020 2021')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    years_range: Annotated[
        Optional[str],
        typer.Option(
            "--years-range",
            "-r",
            help="Range of years to download (e.g., '2020-2022')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Download FIA documents from JSON cache for the specified years."""

    _apply_log_level(log_level)

    years_to_download = _parse_list_and_range_input(years_list_str, years_range, "Year", MIN_YEAR, MAX_YEAR)
    download_fia_documents(years_to_download)


@cli.command(rich_help_panel="FIA Documents", no_args_is_help=True)
def fia_ingest(
    years_list_str: Annotated[
        Optional[str],
        typer.Option(
            "--years",
            "-i",
            help="Space-separated list of years to ingest (e.g., '2020 2021')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    years_range: Annotated[
        Optional[str],
        typer.Option(
            "--years-range",
            "-r",
            help="Range of years to ingest (e.g., '2020-2022')",
            rich_help_panel="Input Options",
        ),
    ] = None,
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Ingest FIA documents from JSON cache into the database."""

    _apply_log_level(log_level)

    years_to_ingest = _parse_list_and_range_input(years_list_str, years_range, "Year", MIN_YEAR, MAX_YEAR)
    ingest_fia_documents_to_db(years_to_ingest)


@cli.command(rich_help_panel="FIA Documents")
def fia_poll(
    no_ingest: Annotated[
        bool,
        typer.Option(
            "--no-ingest",
            "-n",
            help="Do not ingest FIA documents to database when polling",
            rich_help_panel="Customization and Utils",
        ),
    ] = False,
    log_level: Annotated[
        str, typer.Option("--log-level", "-l", help="Set the logging level", case_sensitive=False)
    ] = DEFAULT_LOG_LEVEL,
):
    """Start polling for the latest FIA documents for the current year."""

    _apply_log_level(log_level)
    start_polling(ingest_to_db=not no_ingest)


# endregion FIA Documents


if __name__ == "__main__":
    cli()
