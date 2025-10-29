from __future__ import annotations

import asyncio
from typing import Dict, Iterable, List, Sequence, Type

from .event_bus import EventBus
from .exchanges import BaseExchange, BybitExchange, GateExchange, OKXExchange

EXCHANGE_REGISTRY: Dict[str, Type[BaseExchange]] = {
    "bybit": BybitExchange,
    "okx": OKXExchange,
    "gate": GateExchange,
}


class CEXFeedManager:
    def __init__(
        self,
        event_bus: EventBus,
        order_book_depth: int = 10,
        rest_poll_interval: float = 5.0,
    ) -> None:
        self.event_bus = event_bus
        self.order_book_depth = order_book_depth
        self.rest_poll_interval = rest_poll_interval
        self._exchanges: List[BaseExchange] = []

    def add_exchange(self, exchange: str | Type[BaseExchange], symbols: Sequence[str]) -> BaseExchange:
        if isinstance(exchange, str):
            key = exchange.lower()
            if key not in EXCHANGE_REGISTRY:
                raise ValueError(f"Unsupported exchange '{exchange}'")
            exchange_cls = EXCHANGE_REGISTRY[key]
        else:
            exchange_cls = exchange

        adapter = exchange_cls(
            event_bus=self.event_bus,
            symbols=symbols,
            order_book_depth=self.order_book_depth,
            rest_poll_interval=self.rest_poll_interval,
        )
        self._exchanges.append(adapter)
        return adapter

    async def start(self) -> None:
        await asyncio.gather(*(exchange.start() for exchange in self._exchanges))

    async def stop(self) -> None:
        await asyncio.gather(*(exchange.stop() for exchange in self._exchanges))
