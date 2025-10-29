from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Mapping, Optional


@dataclass(frozen=True)
class TokenConfig:
    """Static token metadata seeded from chain configuration."""

    address: str
    symbol: str
    decimals: int
    name: Optional[str] = None


@dataclass(frozen=True)
class ChainConfig:
    """Holds the metadata required to operate on a particular blockchain."""

    chain_id: int
    name: str
    native_symbol: str
    is_eip1559: bool
    default_http_provider: str
    default_ws_provider: Optional[str]
    routers: Mapping[str, str]
    quoters: Mapping[str, str]
    tokens: Mapping[str, TokenConfig]

    def token_by_symbol(self, symbol: str) -> TokenConfig:
        try:
            return self.tokens[symbol.upper()]
        except KeyError as exc:
            raise ValueError(f"Token symbol '{symbol}' is not configured for {self.name}") from exc


def _eth_tokens() -> Dict[str, TokenConfig]:
    return {
        "WETH": TokenConfig(
            address="0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2",
            symbol="WETH",
            decimals=18,
            name="Wrapped Ether",
        ),
        "USDT": TokenConfig(
            address="0xdAC17F958D2ee523a2206206994597C13D831ec7",
            symbol="USDT",
            decimals=6,
            name="Tether USD",
        ),
    }


def _bnb_tokens() -> Dict[str, TokenConfig]:
    return {
        "WBNB": TokenConfig(
            address="0xBB4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c",
            symbol="WBNB",
            decimals=18,
            name="Wrapped BNB",
        ),
        "USDT": TokenConfig(
            address="0x55d398326f99059fF775485246999027B3197955",
            symbol="USDT",
            decimals=18,
            name="Tether USD",
        ),
    }


CHAIN_CONFIGS: Dict[str, ChainConfig] = {
    "ethereum": ChainConfig(
        chain_id=1,
        name="Ethereum Mainnet",
        native_symbol="ETH",
        is_eip1559=True,
        default_http_provider="https://rpc.ankr.com/eth",
        default_ws_provider="wss://rpc.ankr.com/eth/ws",
        routers={
            "uniswap_v2": "0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D",
            "uniswap_v3": "0xE592427A0AEce92De3Edee1F18E0157C05861564",
        },
        quoters={
            "uniswap_v3": "0xb27308f9F90D607463bb33eA1BeBb41C27CE5AB6",
        },
        tokens=_eth_tokens(),
    ),
    "bnb": ChainConfig(
        chain_id=56,
        name="BNB Chain",
        native_symbol="BNB",
        is_eip1559=False,
        default_http_provider="https://bsc-dataseed.binance.org",
        default_ws_provider="wss://bsc-ws-node.nariox.org:443",
        routers={
            "pancakeswap_v2": "0x10ED43C718714eb63d5aA57B78B54704E256024E",
            "uniswap_v2": "0x10ED43C718714eb63d5aA57B78B54704E256024E",
        },
        quoters={},
        tokens=_bnb_tokens(),
    ),
}
