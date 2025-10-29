from __future__ import annotations

import asyncio
import importlib
import inspect
import logging
import random
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

import ccxt
from ccxt.base.errors import BaseError, NetworkError, RateLimitExceeded

from ..event_bus import EventBus
from ..models import EventType, ExchangeEvent, FundingRateData, OrderBookData, OrderBookLevel, TickerData

try:  # pragma: no cover - ccxtpro is optional
    ccxtpro_module = importlib.import_module("ccxt.pro")
except ModuleNotFoundError:  # pragma: no cover - fallback path
    ccxtpro_module = None


logger = logging.getLogger(__name__)


class Backoff:
    def __init__(
        self,
        base: float = 1.0,
        factor: float = 2.0,
        max_delay: float = 60.0,
        jitter: float = 0.3,
    ) -> None:
        self.base = base
        self.factor = factor
        self.max_delay = max_delay
        self.jitter = jitter
        self.attempt = 0

    def reset(self) -> None:
        self.attempt = 0

    def next_delay(self) -> float:
        delay = min(self.max_delay, self.base * (self.factor ** self.attempt))
        self.attempt += 1
        jitter_amount = delay * self.jitter
        return delay + random.uniform(-jitter_amount, jitter_amount)


class BaseExchange:
    """Base exchange adapter with WebSocket-first strategy and REST fallback."""

    exchange_id: str

    def __init__(
        self,
        event_bus: EventBus,
        symbols: Iterable[str],
        order_book_depth: int = 10,
        rest_poll_interval: float = 5.0,
    ) -> None:
        if not getattr(self, "exchange_id", None):
            raise ValueError("exchange_id must be defined on the subclass")

        self.event_bus = event_bus
        self.symbols = [self._normalize_symbol(s) for s in symbols]
        self.order_book_depth = order_book_depth
        self.rest_poll_interval = rest_poll_interval

        self._running = False
        self._tasks: List[asyncio.Task] = []
        self._symbol_map: Dict[str, str] = {}
        self._backoffs: Dict[str, Backoff] = {}

        self.rest_client = self._create_ccxt_client(pro=False)
        self.ws_client = self._create_ccxt_client(pro=True) if self._has_ccxtpro() else None
        self._markets_loaded = False

    # ------------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------------

    async def start(self) -> None:
        await self._initialize()
        self._running = True
        await self._launch_tasks()

    async def stop(self) -> None:
        self._running = False
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

        await self._close_clients()

    async def _launch_tasks(self) -> None:
        for symbol in self.symbols:
            self._tasks.append(asyncio.create_task(self._run_order_book_feed(symbol)))
            self._tasks.append(asyncio.create_task(self._run_ticker_feed(symbol)))
            self._tasks.append(asyncio.create_task(self._run_funding_feed(symbol)))

    async def _initialize(self) -> None:
        await self._call_async(self.rest_client.load_markets)
        self._markets_loaded = True

    async def _close_clients(self) -> None:
        close_tasks = []
        for client in filter(None, [self.ws_client, self.rest_client]):
            if hasattr(client, "close"):
                result = client.close()
                if inspect.isawaitable(result):
                    close_tasks.append(result)
        if close_tasks:
            await asyncio.gather(*close_tasks, return_exceptions=True)

    # ------------------------------------------------------------------
    # feeds
    # ------------------------------------------------------------------

    async def _run_order_book_feed(self, normalized_symbol: str) -> None:
        backoff = self._get_backoff(f"orderbook:{normalized_symbol}")
        while self._running:
            try:
                exchange_symbol = await self._get_exchange_symbol(normalized_symbol)
                data = await self._watch("orderbook", exchange_symbol)
                if not data:
                    await asyncio.sleep(self.rest_poll_interval)
                    continue

                order_book = self._parse_order_book(normalized_symbol, exchange_symbol, data)
                await self.event_bus.emit(
                    ExchangeEvent(event_type=EventType.ORDERBOOK, data=order_book)
                )
                backoff.reset()
            except asyncio.CancelledError:  # pragma: no cover - cooperative cancellation
                raise
            except Exception as exc:  # pragma: no cover - network errors
                delay = backoff.next_delay()
                logger.warning(
                    "Order book feed error on %s %s: %s (retry in %.2fs)",
                    self.exchange_id,
                    normalized_symbol,
                    exc,
                    delay,
                )
                await asyncio.sleep(delay)

    async def _run_ticker_feed(self, normalized_symbol: str) -> None:
        backoff = self._get_backoff(f"ticker:{normalized_symbol}")
        while self._running:
            try:
                exchange_symbol = await self._get_exchange_symbol(normalized_symbol)
                data = await self._watch("ticker", exchange_symbol)
                if not data:
                    await asyncio.sleep(self.rest_poll_interval)
                    continue

                ticker = self._parse_ticker(normalized_symbol, exchange_symbol, data)
                await self.event_bus.emit(
                    ExchangeEvent(event_type=EventType.TICKER, data=ticker)
                )
                backoff.reset()
            except asyncio.CancelledError:  # pragma: no cover
                raise
            except Exception as exc:
                delay = backoff.next_delay()
                logger.warning(
                    "Ticker feed error on %s %s: %s (retry in %.2fs)",
                    self.exchange_id,
                    normalized_symbol,
                    exc,
                    delay,
                )
                await asyncio.sleep(delay)

    async def _run_funding_feed(self, normalized_symbol: str) -> None:
        backoff = self._get_backoff(f"funding:{normalized_symbol}")
        while self._running:
            try:
                exchange_symbol = await self._get_exchange_symbol(normalized_symbol)
                data = await self._watch("funding", exchange_symbol)
                if not data:
                    await asyncio.sleep(self.rest_poll_interval)
                    continue

                funding = self._parse_funding(normalized_symbol, exchange_symbol, data)
                if funding:
                    await self.event_bus.emit(
                        ExchangeEvent(event_type=EventType.FUNDING_RATE, data=funding)
                    )
                backoff.reset()
            except asyncio.CancelledError:  # pragma: no cover
                raise
            except Exception as exc:
                delay = backoff.next_delay()
                logger.warning(
                    "Funding feed error on %s %s: %s (retry in %.2fs)",
                    self.exchange_id,
                    normalized_symbol,
                    exc,
                    delay,
                )
                await asyncio.sleep(delay)

    # ------------------------------------------------------------------
    # data parsing
    # ------------------------------------------------------------------

    def _parse_order_book(
        self,
        normalized_symbol: str,
        exchange_symbol: str,
        raw: Dict[str, Any],
    ) -> OrderBookData:
        timestamp = self._timestamp_to_datetime(raw.get("timestamp"))
        bids = [
            OrderBookLevel(price=float(price), amount=float(amount))
            for price, amount in (raw.get("bids") or [])[: self.order_book_depth]
        ]
        asks = [
            OrderBookLevel(price=float(price), amount=float(amount))
            for price, amount in (raw.get("asks") or [])[: self.order_book_depth]
        ]
        return OrderBookData(
            exchange=self.exchange_id,
            symbol=normalized_symbol,
            timestamp=timestamp,
            bids=bids,
            asks=asks,
        )

    def _parse_ticker(
        self,
        normalized_symbol: str,
        exchange_symbol: str,
        raw: Dict[str, Any],
    ) -> TickerData:
        timestamp = self._timestamp_to_datetime(raw.get("timestamp"))
        return TickerData(
            exchange=self.exchange_id,
            symbol=normalized_symbol,
            timestamp=timestamp,
            last_price=_safe_float(raw, "last"),
            bid=_safe_float(raw, "bid"),
            ask=_safe_float(raw, "ask"),
            volume_24h=_safe_float(raw, "baseVolume"),
        )

    def _parse_funding(
        self,
        normalized_symbol: str,
        exchange_symbol: str,
        raw: Dict[str, Any],
    ) -> Optional[FundingRateData]:
        if not raw:
            return None

        timestamp = self._timestamp_to_datetime(raw.get("timestamp"))
        next_funding_time = raw.get("nextFundingTime") or raw.get("nextFundingRateTime")
        return FundingRateData(
            exchange=self.exchange_id,
            symbol=normalized_symbol,
            timestamp=timestamp,
            funding_rate=_safe_float(raw, "fundingRate"),
            next_funding_time=self._timestamp_to_datetime(next_funding_time) if next_funding_time else None,
        )

    # ------------------------------------------------------------------
    # symbol handling
    # ------------------------------------------------------------------

    async def _get_exchange_symbol(self, normalized_symbol: str) -> str:
        if normalized_symbol in self._symbol_map:
            return self._symbol_map[normalized_symbol]

        if not self._markets_loaded:
            await self._initialize()

        clean = self._normalize_symbol(normalized_symbol)
        candidates = [
            market for market in self.rest_client.markets.values()
            if self._normalize_symbol(market["symbol"]) == clean
        ]

        if not candidates:
            raise KeyError(f"Symbol {normalized_symbol} not found for {self.exchange_id}")

        market = self._select_market_candidate(candidates)
        self._symbol_map[normalized_symbol] = market["symbol"]
        return market["symbol"]

    @staticmethod
    def _normalize_symbol(symbol: str) -> str:
        if ":" in symbol:
            symbol = symbol.split(":", 1)[0]
        return "".join(ch for ch in symbol if ch.isalnum()).upper()

    def _select_market_candidate(self, candidates: List[Dict[str, Any]]) -> Dict[str, Any]:
        for market in candidates:
            market_type = (market.get("type") or "").lower()
            if market.get("contract") and (market.get("swap") or "swap" in market_type or "perpetual" in market_type):
                return market

        for market in candidates:
            if market.get("contract"):
                return market

        return candidates[0]

    # ------------------------------------------------------------------
    # communication helpers
    # ------------------------------------------------------------------

    async def _watch(self, feed: str, symbol: str) -> Dict[str, Any]:
        pro_client = self.ws_client
        try_methods = []

        if feed == "orderbook":
            try_methods.append((pro_client, "watch_order_book", "watch_order_book"))
            try_methods.append((self.rest_client, "fetch_order_book", "fetch_order_book"))
        elif feed == "ticker":
            try_methods.append((pro_client, "watch_ticker", "watch_ticker"))
            try_methods.append((self.rest_client, "fetch_ticker", "fetch_ticker"))
        elif feed == "funding":
            try_methods.append((pro_client, "watch_funding_rate", "watch_funding_rate"))
            try_methods.append((self.rest_client, "fetch_funding_rate", "fetch_funding_rate"))
        else:
            raise ValueError(f"Unknown feed: {feed}")

        for client, ws_method, rest_method in try_methods:
            if client is None:
                continue

            method_name = ws_method if client is pro_client else rest_method
            method = self._method_if_available(client, method_name)
            if not method:
                continue

            try:
                params = self._extra_params(feed, client) or {}
                if client is pro_client:
                    return await self._call_ws_method(method, feed, symbol, params)
                return await self._call_rest_method(method, feed, symbol, params)
            except RateLimitExceeded:
                await asyncio.sleep(self.rest_poll_interval)
                continue
            except NetworkError:
                await self._handle_network_error(client)
            except BaseError:
                continue

        raise RuntimeError(f"No available method for {feed} on {self.exchange_id}")

    def _extra_params(self, feed: str, client: Any) -> Optional[Dict[str, Any]]:
        return None

    async def _call_ws_method(self, method, feed: str, symbol: str, params: Dict[str, Any]):
        call_params = dict(params) if params else {}
        limit = None

        if feed == "orderbook":
            limit = call_params.pop("limit", self.order_book_depth)
        else:
            limit = call_params.pop("limit", None)

        if limit is not None:
            if call_params:
                return await self._call_async(method, symbol, limit, call_params)
            return await self._call_async(method, symbol, limit)

        if call_params:
            return await self._call_async(method, symbol, call_params)

        return await self._call_async(method, symbol)

    async def _call_rest_method(self, method, feed: str, symbol: str, params: Dict[str, Any]):
        call_params = dict(params) if params else {}

        if feed == "orderbook":
            limit = call_params.pop("limit", self.order_book_depth)
            if call_params and limit is not None:
                result = await self._call_async(method, symbol, limit, call_params)
            elif limit is not None:
                result = await self._call_async(method, symbol, limit)
            elif call_params:
                result = await self._call_async(method, symbol, call_params)
            else:
                result = await self._call_async(method, symbol)
        else:
            if call_params:
                result = await self._call_async(method, symbol, call_params)
            else:
                result = await self._call_async(method, symbol)

        await asyncio.sleep(self.rest_poll_interval)
        return result

    async def _handle_network_error(self, client: Any) -> None:
        if hasattr(client, "close"):
            result = client.close()
            if inspect.isawaitable(result):
                await result

    def _method_if_available(self, client: Any, method_name: str):
        candidates = [method_name]
        if "_" in method_name:
            parts = method_name.split("_")
            camel = parts[0] + "".join(part.capitalize() for part in parts[1:])
            candidates.append(camel)
        else:
            snake = ""
            for char in method_name:
                if char.isupper():
                    snake += "_" + char.lower()
                else:
                    snake += char
            candidates.append(snake.lstrip("_"))

        for name in dict.fromkeys(candidates):
            if hasattr(client, name):
                method = getattr(client, name)
                if callable(method):
                    return method
        return None

    async def _call_async(self, method, *args, **kwargs):
        if method is None:
            raise RuntimeError("Method not available")

        result = method(*args, **kwargs)
        if inspect.isawaitable(result):
            return await result
        return result

    def _get_backoff(self, key: str) -> Backoff:
        if key not in self._backoffs:
            self._backoffs[key] = Backoff()
        return self._backoffs[key]

    def _create_ccxt_client(self, pro: bool) -> Any:
        params: Dict[str, Any] = {"enableRateLimit": True}
        if pro and self._has_ccxtpro():
            cls = getattr(ccxtpro_module, self.exchange_id)
            return cls(params)
        cls = getattr(ccxt, self.exchange_id)
        return cls(params)

    def _has_ccxtpro(self) -> bool:
        return bool(ccxtpro_module and hasattr(ccxtpro_module, self.exchange_id))

    @staticmethod
    def _timestamp_to_datetime(value: Any) -> datetime:
        if isinstance(value, datetime):
            return value
        if value is None:
            return datetime.utcnow()
        if isinstance(value, (int, float)):
            if value > 1e12:
                value = value / 1000
            return datetime.utcfromtimestamp(value)
        return datetime.utcnow()


def _safe_float(data: Dict[str, Any], key: str) -> Optional[float]:
    value = data.get(key)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
