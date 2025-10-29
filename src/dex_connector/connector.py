from __future__ import annotations

from decimal import Decimal
from typing import Dict, Optional

from web3 import Web3

from .account import AccountManager
from .config import CHAIN_CONFIGS, ChainConfig, TokenConfig
from .erc20 import ERC20Helper, TokenRegistry, descale_amount, scale_amount
from .provider import build_web3
from .routers import PancakeSwapRouter, UniswapV2Router, UniswapV3Router
from .utils import compute_slippage_adjusted_amount


class DexConnector:
    """High-level façade for interacting with configured DEX integrations."""

    def __init__(
        self,
        chain: str,
        provider_uri: Optional[str] = None,
        use_websocket: bool = False,
        token_registry: Optional[TokenRegistry] = None,
        web3: Optional[Web3] = None,
    ) -> None:
        if chain not in CHAIN_CONFIGS:
            raise ValueError(f"Unsupported chain '{chain}'. Available chains: {', '.join(CHAIN_CONFIGS)}")
        self.chain_config: ChainConfig = CHAIN_CONFIGS[chain]
        self.web3: Web3 = web3 or build_web3(self.chain_config, provider_uri=provider_uri, use_websocket=use_websocket)
        self.token_registry = token_registry or TokenRegistry(self.web3, self.chain_config)
        self.erc20 = ERC20Helper(self.web3, self.chain_config, registry=self.token_registry)
        self._routers: Dict[str, object] = {}

    def get_account_manager(self, private_key: str) -> AccountManager:
        return AccountManager(self.web3, self.chain_config, private_key)

    def _get_uniswap_v2_router(self) -> UniswapV2Router:
        router_address = self.chain_config.routers.get("uniswap_v2")
        if not router_address:
            raise RuntimeError("Uniswap v2 router is not configured for this chain")
        router = self._routers.get("uniswap_v2")
        if isinstance(router, UniswapV2Router):
            return router
        router = UniswapV2Router(self.web3, router_address)
        self._routers["uniswap_v2"] = router
        return router

    def _get_pancakeswap_router(self) -> PancakeSwapRouter:
        router_address = self.chain_config.routers.get("pancakeswap_v2")
        if not router_address:
            raise RuntimeError("PancakeSwap router is not configured for this chain")
        router = self._routers.get("pancakeswap_v2")
        if isinstance(router, PancakeSwapRouter):
            return router
        router = PancakeSwapRouter(self.web3, router_address)
        self._routers["pancakeswap_v2"] = router
        return router

    def _get_uniswap_v3_router(self) -> UniswapV3Router:
        router_address = self.chain_config.routers.get("uniswap_v3")
        if not router_address:
            raise RuntimeError("Uniswap v3 router is not configured for this chain")
        quoter_address = self.chain_config.quoters.get("uniswap_v3")
        router = self._routers.get("uniswap_v3")
        if isinstance(router, UniswapV3Router):
            return router
        router = UniswapV3Router(self.web3, router_address, quoter_address=quoter_address)
        self._routers["uniswap_v3"] = router
        return router

    def get_router(self, name: str):
        lowered = name.lower()
        if lowered in {"uniswap", "uniswap_v2"}:
            return self._get_uniswap_v2_router()
        if lowered in {"pancakeswap", "pancakeswap_v2"}:
            return self._get_pancakeswap_router()
        if lowered in {"uniswap_v3", "uniswap3"}:
            return self._get_uniswap_v3_router()
        raise ValueError(f"Unsupported router '{name}'")

    def fetch_spot_quote(
        self,
        base_symbol: str,
        quote_symbol: str,
        amount: Decimal | int | float = Decimal("1"),
        dex_preference: Optional[str] = None,
        fee: int = 3_000,
    ) -> dict:
        base_symbol = base_symbol.upper()
        quote_symbol = quote_symbol.upper()

        base_config: TokenConfig = self.chain_config.token_by_symbol(base_symbol)
        quote_config: TokenConfig = self.chain_config.token_by_symbol(quote_symbol)

        base_metadata = self.token_registry.get_by_symbol(base_symbol, fallback=base_config)
        quote_metadata = self.token_registry.get_by_symbol(quote_symbol, fallback=quote_config)

        amount_in = scale_amount(amount, base_metadata.decimals)

        if dex_preference:
            router_name = dex_preference.lower()
        else:
            # Prefer v3 when available on the chain
            router_name = "uniswap_v3" if "uniswap_v3" in self.chain_config.routers else "uniswap_v2"
            if router_name == "uniswap_v2" and "pancakeswap_v2" in self.chain_config.routers:
                router_name = "pancakeswap_v2"

        if router_name in {"uniswap_v3"}:
            router = self._get_uniswap_v3_router()
            amount_out = router.quote_exact_input_single(
                token_in=base_metadata.address,
                token_out=quote_metadata.address,
                fee=fee,
                amount_in=amount_in,
            )
            min_out = compute_slippage_adjusted_amount(amount_out, 0)
            dex_used = "uniswap_v3"
        else:
            if router_name in {"pancakeswap", "pancakeswap_v2"}:
                router = self._get_pancakeswap_router()
                dex_used = "pancakeswap_v2"
            else:
                router = self._get_uniswap_v2_router()
                dex_used = "uniswap_v2"
            amounts = router.quote_exact_input(amount_in, [base_metadata.address, quote_metadata.address])
            amount_out = int(amounts[-1])
            min_out = compute_slippage_adjusted_amount(amount_out, 0)

        price = Decimal(amount_out) / Decimal(amount_in) if amount_in else Decimal(0)
        return {
            "dex": dex_used,
            "base": base_metadata,
            "quote": quote_metadata,
            "amount_in": amount_in,
            "amount_out": amount_out,
            "min_out": min_out,
            "price": price,
            "amount_in_decimal": descale_amount(amount_in, base_metadata.decimals),
            "amount_out_decimal": descale_amount(amount_out, quote_metadata.decimals),
        }
