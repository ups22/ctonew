#!/usr/bin/env python3
import asyncio
import logging
import signal
import sys
from datetime import datetime

sys.path.insert(0, "/home/engine/project/src")

from cex_data_feeds import EventBus, ExchangeEvent, EventType
from cex_data_feeds.manager import CEXFeedManager
from cex_data_feeds.models import FundingRateData, OrderBookData, TickerData

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

logger = logging.getLogger("demo")


def format_timestamp(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


async def on_orderbook_update(event: ExchangeEvent) -> None:
    data: OrderBookData = event.data
    if not data.bids or not data.asks:
        return
    best_bid = data.bids[0]
    best_ask = data.asks[0]
    logger.info(
        "[ORDERBOOK] %s %s | Bid: %.2f @ %.4f | Ask: %.2f @ %.4f | Spread: %.4f",
        data.exchange.upper(),
        data.symbol,
        best_bid.amount,
        best_bid.price,
        best_ask.amount,
        best_ask.price,
        best_ask.price - best_bid.price,
    )


async def on_ticker_update(event: ExchangeEvent) -> None:
    data: TickerData = event.data
    logger.info(
        "[TICKER] %s %s | Last: %.2f | Bid: %s | Ask: %s | Volume 24h: %s",
        data.exchange.upper(),
        data.symbol,
        data.last_price or 0.0,
        f"{data.bid:.2f}" if data.bid else "N/A",
        f"{data.ask:.2f}" if data.ask else "N/A",
        f"{data.volume_24h:.2f}" if data.volume_24h else "N/A",
    )


async def on_funding_update(event: ExchangeEvent) -> None:
    data: FundingRateData = event.data
    next_time_str = format_timestamp(data.next_funding_time) if data.next_funding_time else "N/A"
    logger.info(
        "[FUNDING] %s %s | Rate: %.6f%% | Next: %s",
        data.exchange.upper(),
        data.symbol,
        (data.funding_rate or 0.0) * 100,
        next_time_str,
    )


async def main():
    loop = asyncio.get_running_loop()
    stop_event = asyncio.Event()

    def _handle_shutdown(signame: str) -> None:
        if not stop_event.is_set():
            logger.info("Received %s, shutting down gracefully...", signame)
            stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, lambda s=sig: _handle_shutdown(s.name))
        except NotImplementedError:
            signal.signal(sig, lambda signum, frame: _handle_shutdown(signal.Signals(signum).name))

    event_bus = EventBus()
    event_bus.on(EventType.ORDERBOOK, on_orderbook_update)
    event_bus.on(EventType.TICKER, on_ticker_update)
    event_bus.on(EventType.FUNDING_RATE, on_funding_update)

    manager = CEXFeedManager(
        event_bus=event_bus,
        order_book_depth=5,
        rest_poll_interval=10.0,
    )

    symbols = ["BTCUSDT", "ETHUSDT"]

    logger.info("Adding Bybit...")
    manager.add_exchange("bybit", symbols)

    logger.info("Adding OKX...")
    manager.add_exchange("okx", symbols)

    logger.info("Adding Gate...")
    manager.add_exchange("gate", symbols)

    logger.info("Starting feeds...")
    await manager.start()

    logger.info("Feeds running. Press Ctrl+C to stop.")
    await stop_event.wait()

    logger.info("Stopping feeds...")
    await manager.stop()
    logger.info("Done.")


if __name__ == "__main__":
    asyncio.run(main())
