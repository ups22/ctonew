"""Application entrypoint for Arbitrage MCP."""

from __future__ import annotations

import asyncio
import signal
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from src.core.config import settings
from src.core.events import event_bus
from src.core.logging import configure_logging, get_logger


@asynccontextmanager
async def lifespan() -> AsyncIterator[None]:
    """Manage application resources lifecycle."""

    await event_bus.publish("app:start", {"environment": settings.environment})
    try:
        yield
    finally:
        await event_bus.publish("app:stop", {})


async def run() -> None:
    """Run the Arbitrage MCP application."""

    configure_logging(settings.log_level)
    logger = get_logger("arbitrage-mcp")
    logger.info("Starting Arbitrage MCP")

    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            # Signal handling may not be supported (e.g., on Windows or in tests).
            pass

    async with lifespan():
        logger.info(
            "Application boot complete",
            extra={
                "environment": settings.environment,
                "web3_rpc_url": settings.web3_rpc_url,
            },
        )
        await stop_event.wait()

    logger.info("Arbitrage MCP shutdown complete")


def main() -> None:
    """Entrypoint compatible with synchronous execution."""

    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
