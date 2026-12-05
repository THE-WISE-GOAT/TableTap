"""In-process pub/sub for staff SSE streams.

One queue per connected staff tab, partitioned by ``restaurant_id``. Publishing
never blocks a request: a slow or dead client drops events rather than stalling
order acceptance. The client re-syncs with a full fetch when it reconnects.

Single-process only. Running more than one uvicorn worker would split the
subscriber set, so before scaling out move this to Redis pub/sub or Postgres
``LISTEN/NOTIFY`` and keep this module's interface.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from collections import defaultdict
from typing import Any


def format_sse(event: str, data: dict[str, Any], event_id: str | None = None) -> str:
    """Encode one Server-Sent Event frame."""
    lines: list[str] = []
    if event_id is not None:
        lines.append(f"id: {event_id}")
    lines.append(f"event: {event}")
    payload = json.dumps(data, separators=(",", ":"), default=str)
    for line in payload.splitlines() or [""]:
        lines.append(f"data: {line}")
    return "\n".join(lines) + "\n\n"


class OrderBroker:
    def __init__(self, max_queue_size: int = 100) -> None:
        self._subscribers: dict[uuid.UUID, set[asyncio.Queue[str]]] = defaultdict(set)
        self._max_queue_size = max_queue_size

    def subscribe(self, restaurant_id: uuid.UUID) -> asyncio.Queue[str]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=self._max_queue_size)
        self._subscribers[restaurant_id].add(queue)
        return queue

    def unsubscribe(self, restaurant_id: uuid.UUID, queue: asyncio.Queue[str]) -> None:
        subscribers = self._subscribers.get(restaurant_id)
        if not subscribers:
            return
        subscribers.discard(queue)
        if not subscribers:
            self._subscribers.pop(restaurant_id, None)

    def publish(
        self,
        restaurant_id: uuid.UUID,
        event: str,
        data: dict[str, Any],
        event_id: str | None = None,
    ) -> None:
        frame = format_sse(event, data, event_id)
        for queue in list(self._subscribers.get(restaurant_id, ())):
            try:
                queue.put_nowait(frame)
            except asyncio.QueueFull:
                # A stalled client must not back-pressure the kitchen.
                continue

    def subscriber_count(self, restaurant_id: uuid.UUID) -> int:
        return len(self._subscribers.get(restaurant_id, ()))


broker = OrderBroker()
