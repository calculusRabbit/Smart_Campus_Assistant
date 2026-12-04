"""Single-process notification hub for live student chat."""

import asyncio
from collections import defaultdict
from threading import RLock
from typing import Any


class ChatLiveHub:
    """Distribute conversation events across local threads."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._subscribers: dict[int, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)
        self._loops: dict[
            asyncio.Queue[dict[str, Any]],
            asyncio.AbstractEventLoop | None,
        ] = {}

    def subscribe(self, conversation_id: int) -> asyncio.Queue[dict[str, Any]]:
        """Register a bounded queue and its owning event loop."""
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        with self._lock:
            self._subscribers[conversation_id].add(queue)
            self._loops[queue] = loop

        return queue

    def unsubscribe(
        self,
        conversation_id: int,
        queue: asyncio.Queue[dict[str, Any]],
    ) -> None:
        """Remove a subscriber without disturbing other connections."""
        with self._lock:
            subscribers = self._subscribers.get(conversation_id)

            if subscribers is not None:
                subscribers.discard(queue)
                if not subscribers:
                    self._subscribers.pop(conversation_id, None)

            self._loops.pop(queue, None)

    def _enqueue(
        self,
        conversation_id: int,
        queue: asyncio.Queue[dict[str, Any]],
        event: dict[str, Any],
    ) -> None:
        """Deliver on the subscriber's event-loop thread."""
        with self._lock:
            if queue not in self._subscribers.get(conversation_id, ()):
                return

            try:
                queue.put_nowait(event.copy())
            except asyncio.QueueFull:
                self.unsubscribe(conversation_id, queue)

    def publish(
        self,
        conversation_id: int,
        event: dict[str, Any],
    ) -> None:
        """Publish safely from a REST thread or async event loop."""
        with self._lock:
            subscribers = [
                (queue, self._loops.get(queue))
                for queue in self._subscribers.get(conversation_id, ())
            ]

        for queue, loop in subscribers:
            if loop is None:
                self._enqueue(conversation_id, queue, event)
            elif loop.is_closed():
                self.unsubscribe(conversation_id, queue)
            else:
                try:
                    loop.call_soon_threadsafe(
                        self._enqueue,
                        conversation_id,
                        queue,
                        event.copy(),
                    )
                except RuntimeError:
                    self.unsubscribe(conversation_id, queue)


chat_live_hub = ChatLiveHub()
