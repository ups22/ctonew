from __future__ import annotations

from typing import Optional

from web3 import Web3
from web3.middleware import geth_poa_middleware
from web3.providers.rpc import HTTPProvider
from web3.providers.websocket import WebsocketProvider

from .config import ChainConfig


def build_web3(
    chain_config: ChainConfig,
    provider_uri: Optional[str] = None,
    use_websocket: bool = False,
) -> Web3:
    """Create a :class:`web3.Web3` instance for the given chain."""

    if provider_uri:
        uri = provider_uri
    else:
        uri = chain_config.default_ws_provider if use_websocket else chain_config.default_http_provider
        if uri is None:
            raise ValueError(
                "No default provider URI available for the requested transport. Provide a provider URI explicitly."
            )

    if uri.startswith("ws"):
        provider = WebsocketProvider(uri)
    else:
        provider = HTTPProvider(uri)

    web3 = Web3(provider)

    # Chains based on clique/POA consensus (such as BNB Chain) require the POA middleware
    if chain_config.chain_id in {56, 97}:
        web3.middleware_onion.inject(geth_poa_middleware, layer=0)

    return web3
