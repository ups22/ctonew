import pytest

from src.core.events import EventBus


@pytest.mark.asyncio
async def test_event_bus_dispatches_payload() -> None:
    bus = EventBus()
    received: list[int] = []

    async def handler(payload: dict[str, int]) -> None:
        received.append(payload["value"])

    bus.subscribe("test:event", handler)
    await bus.publish("test:event", {"value": 42})

    assert received == [42]
