from __future__ import annotations

import time
from typing import Iterable, List, Sequence

from web3 import Web3

from ..account import AccountManager
from ..utils import compute_slippage_adjusted_amount

UNISWAP_V2_ROUTER_ABI = [
    {
        "name": "getAmountsOut",
        "outputs": [
            {"name": "", "type": "uint256[]"},
        ],
        "inputs": [
            {"name": "amountIn", "type": "uint256"},
            {"name": "path", "type": "address[]"},
        ],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "name": "swapExactTokensForTokens",
        "outputs": [
            {"name": "", "type": "uint256[]"},
        ],
        "inputs": [
            {"name": "amountIn", "type": "uint256"},
            {"name": "amountOutMin", "type": "uint256"},
            {"name": "path", "type": "address[]"},
            {"name": "to", "type": "address"},
            {"name": "deadline", "type": "uint256"},
        ],
        "stateMutability": "nonpayable",
        "type": "function",
    },
]

DEFAULT_DEADLINE_BUFFER = 15 * 60  # 15 minutes


class UniswapV2Router:
    def __init__(self, web3: Web3, router_address: str) -> None:
        self.web3 = web3
        self.address = Web3.to_checksum_address(router_address)
        self.contract = web3.eth.contract(address=self.address, abi=UNISWAP_V2_ROUTER_ABI)

    def quote_exact_input(self, amount_in: int, path: Sequence[str]) -> List[int]:
        checksummed_path = [Web3.to_checksum_address(addr) for addr in path]
        return self.contract.functions.getAmountsOut(amount_in, checksummed_path).call()

    def compute_amount_out(self, amount_in: int, path: Sequence[str], slippage_bps: int) -> int:
        amounts = self.quote_exact_input(amount_in, path)
        quoted_out = amounts[-1]
        return compute_slippage_adjusted_amount(quoted_out, slippage_bps)

    def build_swap_exact_tokens_for_tokens_payload(
        self,
        amount_in: int,
        amount_out_min: int,
        path: Sequence[str],
        recipient: str,
        deadline: int | None = None,
    ) -> dict:
        deadline_val = deadline or int(time.time()) + DEFAULT_DEADLINE_BUFFER
        checksummed_path = [Web3.to_checksum_address(addr) for addr in path]
        data = self.contract.encodeABI(
            fn_name="swapExactTokensForTokens",
            args=[amount_in, amount_out_min, checksummed_path, Web3.to_checksum_address(recipient), deadline_val],
        )
        return {
            "to": self.address,
            "data": data,
            "value": 0,
            "deadline": deadline_val,
            "amount_out_min": amount_out_min,
        }

    def prepare_swap_exact_tokens_for_tokens_transaction(
        self,
        account: AccountManager,
        amount_in: int,
        path: Sequence[str],
        slippage_bps: int,
        recipient: str,
        deadline: int | None = None,
        auto_gas: bool = True,
        gas_limit: int | None = None,
    ) -> dict:
        amounts = self.quote_exact_input(amount_in, path)
        quoted_out = amounts[-1]
        min_out = compute_slippage_adjusted_amount(quoted_out, slippage_bps)
        payload = self.build_swap_exact_tokens_for_tokens_payload(amount_in, min_out, path, recipient, deadline)
        return account.prepare_transaction(
            to=payload["to"],
            data=payload["data"],
            value=payload["value"],
            gas_limit=gas_limit,
            auto_gas=auto_gas,
        )
