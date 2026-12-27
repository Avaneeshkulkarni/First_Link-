import asyncio
from collections import defaultdict
from fastapi import WebSocket


class IncidentWSManager:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, incident_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[incident_id].add(websocket)

    def disconnect(self, incident_id: str, websocket: WebSocket) -> None:
        self._connections[incident_id].discard(websocket)

    async def broadcast(self, incident_id: str, event: dict) -> None:
        dead = []
        for ws in list(self._connections.get(incident_id, set())):
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections[incident_id].discard(ws)

    def broadcast_sync(self, incident_id: str, event: dict) -> None:
        if not self._connections.get(incident_id):
            return
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.broadcast(incident_id, event))
        except RuntimeError:
            pass


ws_manager = IncidentWSManager()
