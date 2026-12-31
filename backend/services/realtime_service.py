"""
realtime_service.py — Real-time broadcasting hub.

metrics_publisher() reads container CPU and memory from Docker for all
CloudPilot-managed containers. It never makes numbers up.
"""

import asyncio
import logging
import subprocess
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class RealtimeHub:
    def __init__(self) -> None:
        self.connections: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, channel: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.connections[channel].add(websocket)

    def disconnect(self, channel: str, websocket: WebSocket) -> None:
        if channel in self.connections and websocket in self.connections[channel]:
            self.connections[channel].remove(websocket)

    async def broadcast(self, channel: str, message: dict[str, Any]) -> None:
        stale: list[WebSocket] = []
        for connection in list(self.connections.get(channel, set())):
            try:
                await connection.send_json(message)
            except Exception:
                stale.append(connection)
        for item in stale:
            self.disconnect(channel, item)


hub = RealtimeHub()


def _docker(*args: str) -> str:
    result = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=10, check=True)
    return result.stdout.strip()


def _get_docker_stats() -> dict[str, float] | None:
    """
    Average CPU and memory use of the running CloudPilot-managed containers,
    or None when there are none or Docker can't be read.
    """
    try:
        # `docker stats` has no --filter option, so look the containers up first.
        ids = _docker("ps", "-q", "--filter", "label=cloudpilot.managed=true").split()
        if not ids:
            return None
        output = _docker("stats", "--no-stream", "--format", "{{.CPUPerc}} {{.MemPerc}}", *ids)
        rows = [[float(value.rstrip("%")) for value in line.split()] for line in output.splitlines()]
        return {
            "cpu": round(sum(row[0] for row in rows) / len(rows), 1),
            "memory": round(sum(row[1] for row in rows) / len(rows), 1),
        }
    except (OSError, subprocess.SubprocessError, ValueError, IndexError, ZeroDivisionError) as exc:
        logger.warning("Could not read Docker stats: %s", exc)
        return None


# Recent readings, so a page has a chart before its first live update.
metrics_history: deque[dict[str, Any]] = deque(maxlen=48)


async def metrics_publisher() -> None:
    """Broadcast real container CPU and memory. Sends nothing when there is no reading."""
    while True:
        stats = await asyncio.to_thread(_get_docker_stats)
        if stats:
            payload = {**stats, "timestamp": datetime.now(timezone.utc).isoformat()}
            metrics_history.append(payload)
            await hub.broadcast("metrics", payload)
        await asyncio.sleep(2)


async def logs_publisher() -> None:
    """
    Emit a heartbeat log every 5 seconds so the logs page always has activity.
    Real deployment logs are emitted directly from deployment_service.py.
    """
    while True:
        payload = {
            "service": "cloudpilot-system",
            "level": "info",
            "message": "System heartbeat — platform running normally",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        await hub.broadcast("logs", payload)
        await asyncio.sleep(5)
