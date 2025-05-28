import reflex as rx

config = rx.Config(
    app_name="app",
    frontend_port=54321,
    backend_port=54322,
    api_url="http://localhost:54322",
    telemetry_enabled=False,
    plugins=[rx.plugins.TailwindV3Plugin()],
)
