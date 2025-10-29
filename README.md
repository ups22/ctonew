# CEX Data Feeds

Async data feeds for centralized exchanges (CEX) with WebSocket-first approach and REST fallbacks.

## Features

- Unified interface for order book (top N levels), ticker/last price, and funding rate data.
- WebSocket subscriptions via [`ccxt.pro`](https://github.com/ccxt/ccxt.pro) when available.
- Automatic REST polling fallback using [`ccxt`](https://github.com/ccxt/ccxt) with jittered exponential backoff and rate-limit awareness.
- Built-in event bus that publishes standardized events for downstream consumers.
- Supports Bybit, OKX, and Gate exchanges with symbol normalization utilities.
- Demo script that subscribes to BTC/USDT and ETH/USDT perpetual markets on multiple exchanges and logs live updates.

## Installation

```bash
pip install -e .
```

> **Note:** `ccxt.pro` is a commercial product that requires a paid license. If you have access, install it alongside this package to enable native WebSocket feeds. Without `ccxt.pro`, the manager transparently falls back to REST polling.

## Usage

1. Ensure you have valid API connectivity (no credentials are required for public market data).
2. Run the demo script:

```bash
python examples/demo.py
```

The demo subscribes to:

- BTCUSDT perpetual swaps on Bybit and OKX
- ETHUSDT perpetual swaps on Bybit and OKX

It logs order book top-of-book, ticker updates, and funding rate information to the console.

## Architecture

- `cex_data_feeds.event_bus.EventBus`: asynchronous pub/sub bus used by the exchanges to emit structured events.
- `cex_data_feeds.manager.CEXFeedManager`: orchestrates multiple exchange adapters.
- `cex_data_feeds.exchanges.BaseExchange`: shared logic for WebSocket/REST handling, reconnection, and normalization.
- Exchange adapters (`BybitExchange`, `OKXExchange`, `GateExchange`) inherit from `BaseExchange`.
- Data models (`OrderBookData`, `TickerData`, `FundingRateData`, `ExchangeEvent`) define the normalized payloads.

## Extending

To add a new exchange:

1. Implement a subclass of `BaseExchange` with the appropriate `exchange_id` and any required overrides.
2. Register the subclass in `EXCHANGE_REGISTRY` inside `manager.py`.
3. Provide any exchange-specific symbol mappings or parameter tweaks as necessary.

## License

MIT
