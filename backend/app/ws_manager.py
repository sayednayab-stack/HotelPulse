"""WebSocket connection manager for real-time signal broadcasting."""

import json
import uuid
from typing import Any

from fastapi import WebSocket
from loguru import logger


class ConnectionManager:
    """Manages WebSocket connections and broadcasts to connected clients."""

    def __init__(self) -> None:
        self._connections: dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket) -> str:
        """Accept a new WebSocket connection and register it."""
        await websocket.accept()
        conn_id = str(uuid.uuid4())[:8]
        self._connections[conn_id] = websocket
        logger.info(f"WS client connected: {conn_id} (total: {len(self._connections)})")
        return conn_id

    def disconnect(self, conn_id: str) -> None:
        """Remove a WebSocket connection."""
        self._connections.pop(conn_id, None)
        logger.info(f"WS client disconnected: {conn_id} (remaining: {len(self._connections)})")

    async def broadcast(self, event_type: str, data: Any) -> None:
        """Broadcast a JSON message to every connected client."""
        message = json.dumps({"type": event_type, "data": data}, default=str)
        stale: list[str] = []
        for conn_id, ws in self._connections.items():
            try:
                await ws.send_text(message)
            except Exception:
                stale.append(conn_id)
        for conn_id in stale:
            self.disconnect(conn_id)

    @property
    def active_connections(self) -> int:
        return len(self._connections)


# Singleton used across the application
ws_manager = ConnectionManager()
