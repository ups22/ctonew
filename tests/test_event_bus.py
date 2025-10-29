import asyncio
import pytest

from cex_data_feeds.event_bus import EventBus
from cex_data_feeds.models import EventType, ExchangeEvent, TickerData


@pytest.mark.asyncio
async def test_event_bus_emits_to_subscribers():
    bus = EventBus()
    received = []

    async def handler(event):
        received.append(event)

    bus.on(EventType.TICKER, handler)

    event = ExchangeEvent(
        event_type=EventType.TICKER,
        data=TickerData(
            exchange="test",
            symbol="BTCUSDT",
            timestamp=None,
            last_price=100.0,
        ),
    )

    await bus.emit(event)
    assert received == [event]
