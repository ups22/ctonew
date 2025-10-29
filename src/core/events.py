"""Async event bus for inter-component communication."""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable
from typing import Any

EventHandler = Callable[[dict[str, Any]], Awaitable[None]]


class EventBus:
    """Simple asynchronous event bus for publishing and subscribing to events."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)
        self._logger = logging.getLogger(__name__)

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        """Subscribe a handler to a specific event type."""
        self._handlers[event_type].append(handler)

    def unsubscribe(self, event_type: str, handler: EventHandler) -> None:
        """Unsubscribe a handler from a specific event type."""
        if event_type in self._handlers:
            try:
                self._handlers[event_type].remove(handler)
            except ValueError:
                pass

    async def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        """Publish an event to all subscribed handlers."""
        handlers = self._handlers.get(event_type, [])
        if not handlers:
            return

        results = await asyncio.gather(
            *(handler(payload) for handler in handlers),
            return_exceptions=True,
        )

        for handler, result in zip(handlers, results, strict=False):
            if isinstance(result, Exception):
                handler_name = getattr(handler, "__qualname__", repr(handler))
                self._logger.error(
                    "Handler execution failed",
                    exc_info=(
                        type(result),
                        result,
                        result.__traceback__,
                    ),
                    extra={
                        "event_type": event_type,
                        "handler": handler_name,
                    },
                )


event_bus = EventBus()
