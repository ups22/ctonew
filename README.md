# DEX Connector

This project provides a Web3.py driven connector for interacting with popular decentralized exchanges (DEXs) such as Uniswap v2, Uniswap v3, and PancakeSwap. The connector includes helpers for provider bootstrapping, account and nonce management, ERC-20 token utilities, and quote/swap transaction builders with slippage control.

## Features

- HTTP and WebSocket provider bootstrapping for Ethereum and BNB Chain
- Account management from an ECDSA private key with nonce tracking
- ERC-20 helpers for approvals, transfers, and token metadata caching
- Integrations with Uniswap v2/v3 and PancakeSwap routers for quoting and swap transaction construction
- Slippage-aware `minAmountOut` calculations and EIP-1559 fee support where available
- Unit tests covering encoding, amount math, and slippage handling

## Development

Install the project using a modern Python (3.10+):

```bash
pip install -e .[test]
```

Run the unit test suite:

```bash
pytest
```
