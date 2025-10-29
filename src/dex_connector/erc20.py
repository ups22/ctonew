from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN
from functools import lru_cache
from typing import Any, Dict, Iterable, Optional, Union

from web3 import Web3

from .config import ChainConfig, TokenConfig

ERC20_ABI = [
    {
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "inputs": [],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "name": "symbol",
        "outputs": [{"name": "", "type": "string"}],
        "inputs": [],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "name": "name",
        "outputs": [{"name": "", "type": "string"}],
        "inputs": [],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "name": "balanceOf",
        "outputs": [{"name": "", "type": "uint256"}],
        "inputs": [{"name": "account", "type": "address"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "name": "allowance",
        "outputs": [{"name": "", "type": "uint256"}],
        "inputs": [
            {"name": "owner", "type": "address"},
            {"name": "spender", "type": "address"},
        ],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "name": "approve",
        "outputs": [{"name": "", "type": "bool"}],
        "inputs": [
            {"name": "spender", "type": "address"},
            {"name": "amount", "type": "uint256"},
        ],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "name": "transfer",
        "outputs": [{"name": "", "type": "bool"}],
        "inputs": [
            {"name": "recipient", "type": "address"},
            {"name": "amount", "type": "uint256"},
        ],
        "stateMutability": "nonpayable",
        "type": "function",
    },
]


@dataclass(frozen=True)
class TokenMetadata:
    address: str
    symbol: str
    decimals: int
    name: Optional[str] = None


class TokenRegistry:
    """Caches ERC-20 metadata to avoid redundant RPC calls."""

    def __init__(self, web3: Web3, chain_config: Optional[ChainConfig] = None) -> None:
        self.web3 = web3
        self._by_address: Dict[str, TokenMetadata] = {}
        self._by_symbol: Dict[str, TokenMetadata] = {}

        if chain_config:
            for token in chain_config.tokens.values():
                metadata = TokenMetadata(
                    address=Web3.to_checksum_address(token.address),
                    symbol=token.symbol,
                    decimals=token.decimals,
                    name=token.name,
                )
                self._store(metadata)

    def _store(self, metadata: TokenMetadata) -> None:
        address_key = metadata.address.lower()
        self._by_address[address_key] = metadata
        self._by_symbol[metadata.symbol.upper()] = metadata

    def get(self, address: str) -> TokenMetadata:
        checksum = Web3.to_checksum_address(address)
        cached = self._by_address.get(checksum.lower())
        if cached:
            return cached

        contract = self.web3.eth.contract(address=checksum, abi=ERC20_ABI)
        decimals = int(contract.functions.decimals().call())
        symbol = contract.functions.symbol().call()
        name = contract.functions.name().call()
        metadata = TokenMetadata(address=checksum, symbol=symbol, decimals=decimals, name=name)
        self._store(metadata)
        return metadata

    def get_by_symbol(self, symbol: str, fallback: Optional[TokenConfig] = None) -> TokenMetadata:
        upper = symbol.upper()
        cached = self._by_symbol.get(upper)
        if cached:
            return cached
        if fallback is None:
            raise ValueError(f"Token symbol '{symbol}' is not available in the registry")
        metadata = TokenMetadata(
            address=Web3.to_checksum_address(fallback.address),
            symbol=fallback.symbol,
            decimals=fallback.decimals,
            name=fallback.name,
        )
        self._store(metadata)
        return metadata


def scale_amount(amount: Union[str, int, float, Decimal], decimals: int) -> int:
    """Convert a human-readable token amount into base units respecting decimals."""

    if isinstance(amount, int):
        return amount

    decimal_amount = Decimal(str(amount))
    scaling_factor = Decimal(10) ** decimals
    scaled = (decimal_amount * scaling_factor).to_integral_value(rounding=ROUND_DOWN)
    return int(scaled)


def descale_amount(amount: int, decimals: int) -> Decimal:
    """Convert a base unit amount into human readable decimal form."""

    scaling_factor = Decimal(10) ** decimals
    return Decimal(amount) / scaling_factor


class ERC20Helper:
    """Utility helper for common ERC-20 operations."""

    def __init__(self, web3: Web3, chain_config: ChainConfig, registry: Optional[TokenRegistry] = None) -> None:
        self.web3 = web3
        self.chain_config = chain_config
        self.registry = registry or TokenRegistry(web3, chain_config)

    @lru_cache(maxsize=256)
    def _contract(self, address: str):
        checksum = Web3.to_checksum_address(address)
        return self.web3.eth.contract(address=checksum, abi=ERC20_ABI)

    def resolve_token(self, identifier: Union[str, TokenMetadata]) -> TokenMetadata:
        if isinstance(identifier, TokenMetadata):
            return identifier
        if identifier.lower().startswith("0x"):
            return self.registry.get(identifier)
        token_config = self.chain_config.token_by_symbol(identifier)
        return self.registry.get_by_symbol(identifier, fallback=token_config)

    def allowance(self, owner: str, spender: str, token: Union[str, TokenMetadata]) -> int:
        metadata = self.resolve_token(token)
        contract = self._contract(metadata.address)
        return int(contract.functions.allowance(owner, spender).call())

    def build_approval_payload(self, spender: str, amount: int, token: Union[str, TokenMetadata]) -> Dict[str, Any]:
        metadata = self.resolve_token(token)
        contract = self._contract(metadata.address)
        data = contract.encodeABI(fn_name="approve", args=[Web3.to_checksum_address(spender), amount])
        return {
            "to": metadata.address,
            "data": data,
            "value": 0,
        }

    def build_transfer_payload(self, recipient: str, amount: int, token: Union[str, TokenMetadata]) -> Dict[str, Any]:
        metadata = self.resolve_token(token)
        contract = self._contract(metadata.address)
        data = contract.encodeABI(fn_name="transfer", args=[Web3.to_checksum_address(recipient), amount])
        return {
            "to": metadata.address,
            "data": data,
            "value": 0,
        }

    def get_balance(self, owner: str, token: Union[str, TokenMetadata]) -> int:
        metadata = self.resolve_token(token)
        contract = self._contract(metadata.address)
        return int(contract.functions.balanceOf(Web3.to_checksum_address(owner)).call())
