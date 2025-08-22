import os
from typing import Optional

from fastapi import Request
from fastapi.responses import RedirectResponse
from nicegui import app, ui
from starlette.middleware.base import BaseHTTPMiddleware

from app.gui.home import home

if not os.getenv("DOCKER_ENV"):
    from dotenv import load_dotenv

    load_dotenv()

unrestricted_page_routes = {"/login", "/health"}


class AuthMiddleware(BaseHTTPMiddleware):
    """
    This middleware restricts access to all NiceGUI pages.

    It redirects the user to the login page if they are not authenticated.
    """

    async def dispatch(self, request: Request, call_next):
        if not app.storage.user.get("authenticated", False):
            if not request.url.path.startswith("/_nicegui") and request.url.path not in unrestricted_page_routes:
                return RedirectResponse(f"/login?redirect_to={request.url.path}")
        return await call_next(request)


app.add_middleware(AuthMiddleware)


def startup() -> None:
    @ui.page("/login")
    def login() -> Optional[RedirectResponse]:
        def try_login() -> None:  # local function to avoid passing username and password as arguments
            if os.getenv("GUI_PASSWORD") == password.value:
                app.storage.user.update({"authenticated": True})
                ui.navigate.to(home)  # go back to where the user wanted to go
            else:
                ui.notify("Wrong password", color="negative")

        if app.storage.user.get("authenticated", False):
            return RedirectResponse("/")
        with ui.card().classes("absolute-center"):
            password = ui.input("Password", password=True, password_toggle_button=True).on("keydown.enter", try_login)
            ui.button("Log in", on_click=try_login)
        return None
