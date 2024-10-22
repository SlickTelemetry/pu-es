# Built-in
import asyncio
import logging

# External
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

# Project
from app.app import main as app_main


app = FastAPI()

# Lock to prevent multiple concurrent executions
execution_lock = asyncio.Lock()

# Event to signal stopping the operation
stop_event = asyncio.Event()

# Mount the static files directory at '/static'
app.mount("/static", StaticFiles(directory="static"), name="static")


# Route to serve the index.html file
@app.get("/")
async def read_index():
    return FileResponse("static/index.html")


# Set of connected WebSocket clients
connected_clients: set[WebSocket] = set()


# Custom logging handler to send logs to WebSocket clients
class WebSocketLoggingHandler(logging.Handler):
    def __init__(self):
        super().__init__()

    async def emit(self, record):
        message = self.format(record)
        await broadcast_log_message(message)


async def broadcast_log_message(message):
    to_remove = set()
    for websocket in connected_clients:
        try:
            await websocket.send_text(message)
        except WebSocketDisconnect:
            to_remove.add(websocket)
    # Remove disconnected websockets
    for websocket in to_remove:
        connected_clients.remove(websocket)


# Configure logging
logger = logging.getLogger("app_logger")
logger.setLevel(logging.INFO)
# Use the custom handler
websocket_handler = WebSocketLoggingHandler()
logger.addHandler(websocket_handler)


# Endpoint to start the operation
@app.post("/start-operation")
async def start_operation():
    if execution_lock.locked():
        return {"status": "Operation already in progress"}
    else:
        stop_event.clear()  # Clear the stop event before starting
        asyncio.create_task(run_operation())
        return {"status": "Operation started"}


# Endpoint to stop the operation
@app.post("/stop-operation")
async def stop_operation():
    if execution_lock.locked():
        stop_event.set()  # Signal the operation to stop
        return {"status": "Operation stopping"}
    else:
        return {"status": "No operation in progress"}


# Function to run the operation
async def run_operation():
    async with execution_lock:
        logger.info("Operation started")
        try:
            await app_main(2023, 1, 1)  # TODO!: Replace with actual arguments
        except asyncio.CancelledError:
            logger.info("Operation cancelled")
        finally:
            logger.info("Operation completed")


# WebSocket endpoint for real-time updates
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.add(websocket)
    try:
        while True:
            await websocket.receive_text()  # Keep the connection open
    except WebSocketDisconnect:
        connected_clients.remove(websocket)


@cli.command()
def delete_database_volume():
    """
    Deletes the `docker/volumes/db/data` directory.
    """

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
    # External
    import uvicorn

    uvicorn.run(
        "main:app",
        host="localhost",
        log_level="info",
        port=54321,
        reload=True,
        reload_includes=["static/*"],
        reload_excludes=["tests/*.py", "docker/*", "scripts/*", "cache/*", "cli.py"],
    )
