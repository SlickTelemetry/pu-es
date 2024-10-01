# External
import typer

# Project
from app.app import main as app_main


app = typer.Typer()


@app.command()
def run(year: int, gp: int, session: int):
    """
    Run the main function with the provided year, grand prix, and session number.
    """
    if year not in [2023, 2024]:
        typer.echo("Year must be 2023 or 2024")
        raise typer.Exit(code=1)
    if gp < 1 or gp > 24:
        typer.echo("Grand Prix number must be between 1 and 24")
        raise typer.Exit(code=1)
    if session < 1 or session > 5:
        typer.echo("Session number must be between 1 and 5")
        raise typer.Exit(code=1)

    app_main(year, gp, session)


if __name__ == "__main__":
    app()
