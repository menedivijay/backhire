"""Real-time updates over WebSocket.

The app connects to /ws/jobs?token=<login token>. Messages:

  Public (everyone):
    {"type": "job_created" | "job_updated", "job": {...}}
    {"type": "job_deleted", "job_id": 12}

  Logged-in users only:
    {"type": "talent_created" | "talent_updated", "post": {...}}
    {"type": "talent_deleted", "post_id": 3}

  Only the people involved:
    {"type": "application_created" | "application_updated", "application": {...}}
        -> the recruiter who owns the job and the student who applied
    {"type": "application_deleted", "application_id": 5, "job_id": 12}
"""

from typing import Optional

import anyio
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        # socket -> user id (None for anonymous connections)
        self.active: dict[WebSocket, Optional[int]] = {}

    async def connect(self, websocket: WebSocket, user_id: Optional[int]) -> None:
        await websocket.accept()
        self.active[websocket] = user_id

    def disconnect(self, websocket: WebSocket) -> None:
        self.active.pop(websocket, None)

    async def _send(self, targets: list[WebSocket], message: dict) -> None:
        for websocket in targets:
            try:
                await websocket.send_json(message)
            except Exception:
                self.disconnect(websocket)

    async def broadcast(self, message: dict) -> None:
        await self._send(list(self.active), message)

    async def broadcast_authenticated(self, message: dict) -> None:
        await self._send([ws for ws, uid in self.active.items() if uid is not None], message)

    async def send_to_users(self, user_ids: set[int], message: dict) -> None:
        await self._send([ws for ws, uid in list(self.active.items()) if uid in user_ids], message)


manager = ConnectionManager()


def _run(func, *args) -> None:
    """Call an async manager method from a normal (sync) FastAPI route."""
    try:
        anyio.from_thread.run(func, *args)
    except RuntimeError:
        # Not inside a FastAPI worker thread (e.g. the seed script) - skip.
        pass


def broadcast_from_sync(message: dict) -> None:
    _run(manager.broadcast, message)


def broadcast_authenticated_from_sync(message: dict) -> None:
    _run(manager.broadcast_authenticated, message)


def send_to_users_from_sync(user_ids: set[Optional[int]], message: dict) -> None:
    _run(manager.send_to_users, {uid for uid in user_ids if uid is not None}, message)
