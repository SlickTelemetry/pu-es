# Built-in
import asyncio
import logging
from typing import List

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


# Custom websocket manager
class WebSocketManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        # Send message to all connected WebSocket clients
        for connection in self.active_connections:
            await connection.send_text(message)


websocket_manager = WebSocketManager()


# Custom logging handler to send logs to WebSocket clients
class WebSocketLoggingHandler(logging.Handler):
    def __init__(self, manager: WebSocketManager):
        super().__init__()
        self.manager = manager

    def emit(self, record):
        log_entry = self.format(record)
        # Schedule the broadcast of log_entry as an asynchronous task
        asyncio.create_task(self.manager.broadcast(log_entry))


# Configure logging
logger = logging.getLogger("app_logger")
logger.setLevel(logging.INFO)

# Use the custom handler
websocket_handler = WebSocketLoggingHandler(websocket_manager)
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
            # logger.info("Test websocket")
            app_main(2023, 1, 1)  # TODO!: Replace with actual arguments
        except asyncio.CancelledError:
            logger.info("Operation cancelled")
        finally:
            logger.info("Operation completed")


# WebSocket endpoint for real-time updates
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket_manager.connect(websocket)

    # Example 1: Send a message to the frontend that the WebSocket is connected
    await websocket.send_text("WebSocket connected: Receiving log messages")

    try:
        while True:
            await websocket.receive_text()  # Keep the connection open
    except WebSocketDisconnect:
        websocket_manager.disconnect(websocket)
        logger.info("WebSocket disconnected")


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
