"""
WebSocket connection manager for live agent streaming.
"""
import asyncio
import json
from typing import Dict, Set

from fastapi import WebSocket


class ConnectionManager:
    """Manages WebSocket connections grouped by channel (run_id)."""

    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        self._loop: asyncio.AbstractEventLoop = None

    def set_loop(self, loop: asyncio.AbstractEventLoop):
        self._loop = loop

    async def connect(self, websocket: WebSocket, channel: str):
        await websocket.accept()
        if channel not in self.active_connections:
            self.active_connections[channel] = set()
        self.active_connections[channel].add(websocket)

    async def disconnect(self, websocket: WebSocket, channel: str):
        if channel in self.active_connections:
            self.active_connections[channel].discard(websocket)
            if not self.active_connections[channel]:
                del self.active_connections[channel]

    async def broadcast(self, channel: str, data: dict):
        if channel not in self.active_connections:
            return
        dead = set()
        for ws in self.active_connections[channel]:
            try:
                await ws.send_json(data)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self.active_connections[channel].discard(ws)

    def broadcast_from_thread(self, channel: str, data: dict):
        """Thread-safe broadcast for use from the synchronous Agent.run() callback."""
        if self._loop is None:
            return
        asyncio.run_coroutine_threadsafe(
            self.broadcast(channel, data), self._loop
        )


manager = ConnectionManager()
