import os

from nicegui import app, ui

from app import __version__
from app.gui.login import startup

if not os.getenv("DOCKER_ENV"):
    from dotenv import load_dotenv

    load_dotenv()


def run():
    app.on_startup(startup)

    @app.get("/health")
    def health_check_endpoint():
        return {"status": "ok", "version": __version__}

    ui.run(
        port=54321,
        dark=True,
        title="Slickery & Chicanery!",
        storage_secret=os.getenv("GUI_STORAGE_SECRET"),
    )


if __name__ in {"__main__", "__mp_main__"}:
    run()
