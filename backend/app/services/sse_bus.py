import asyncio
import json
from collections import defaultdict
from typing import Any


class SseNotificationBus:
    """In-process pub/sub bus for live SSE notifications per user_id."""

    def __init__(self) -> None:
        self._queues: dict[int, set[asyncio.Queue[str]]] = defaultdict(set)

    def subscribe(self, user_id: int) -> asyncio.Queue[str]:
        q: asyncio.Queue[str] = asyncio.Queue(maxsize=50)
        self._queues[user_id].add(q)
        return q

    def unsubscribe(self, user_id: int, q: asyncio.Queue[str]) -> None:
        self._queues[user_id].discard(q)

    def publish(self, user_id: int, event_type: str, payload: dict[str, Any]) -> None:
        msg = f"event: {event_type}\ndata: {json.dumps(payload)}\n\n"
        for q in list(self._queues.get(user_id, ())):
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                pass


sse_bus = SseNotificationBus()
