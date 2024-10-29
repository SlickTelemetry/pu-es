# Built-in
import asyncio
from typing import List

# External
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

# Project
from app.app import main as app_main
from logger import WebSocketLoggingHandler, logger


app = FastAPI()

# Lock to prevent multiple concurrent executions
execution_lock = asyncio.Lock()

# Event to signal stopping the operation
stop_event = asyncio.Event()

# Get the main event loop
loop = asyncio.get_event_loop()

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
        for connection in self.active_connections:
            await connection.send_text(message)


websocket_manager = WebSocketManager()


def send_log_message(message):
    # Schedule the broadcast coroutine in the main event loop
    loop.call_soon_threadsafe(asyncio.create_task, websocket_manager.broadcast(message))


# Set up the logging handler with the send_log_message function
websocket_handler = WebSocketLoggingHandler(send_log_message)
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
            await asyncio.to_thread(app_main, 2023, 1, 1)  # TODO!: Replace with actual arguments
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
