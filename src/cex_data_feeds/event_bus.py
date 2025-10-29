from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Awaitable, Callable, Dict, List, Union

from .models import ExchangeEvent, EventType

Listener = Callable[[ExchangeEvent], Union[Awaitable[None], None]]


class EventBus:
    """Minimal asynchronous event bus."""

    def __init__(self) -> None:
        self._listeners: Dict[Union[EventType, str], List[Listener]] = defaultdict(list)
        self._lock = asyncio.Lock()

    def on(self, event_type: Union[EventType, str], listener: Listener) -> None:
        """Register a listener for a specific event type.

        Use the special event type "*" to register a global listener for all events.
        """

        self._listeners[event_type].append(listener)

    async def emit(self, event: ExchangeEvent) -> None:
        listeners = list(self._listeners.get(event.event_type, []))
        listeners.extend(self._listeners.get("*", []))

        if not listeners:
            return

        tasks = []
        for listener in listeners:
            try:
                result = listener(event)
            except Exception:
                continue

            if asyncio.iscoroutine(result) or isinstance(result, Awaitable):
                tasks.append(asyncio.create_task(self._run_listener(result)))

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    @staticmethod
    async def _run_listener(coro: Awaitable[None]) -> None:
        try:
            await coro
        except Exception:
            pass
