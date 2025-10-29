from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

from web3 import Web3

from ..account import AccountManager
from ..utils import compute_slippage_adjusted_amount

UNISWAP_V3_ROUTER_ABI = [
    {
        "name": "exactInputSingle",
        "type": "function",
        "stateMutability": "payable",
        "inputs": [
            {
                "components": [
                    {"name": "tokenIn", "type": "address"},
                    {"name": "tokenOut", "type": "address"},
                    {"name": "fee", "type": "uint24"},
                    {"name": "recipient", "type": "address"},
                    {"name": "deadline", "type": "uint256"},
                    {"name": "amountIn", "type": "uint256"},
                    {"name": "amountOutMinimum", "type": "uint256"},
                    {"name": "sqrtPriceLimitX96", "type": "uint160"},
                ],
                "name": "params",
                "type": "tuple",
            }
        ],
        "outputs": [
            {"name": "amountOut", "type": "uint256"},
        ],
    }
]

UNISWAP_V3_QUOTER_ABI = [
    {
        "name": "quoteExactInputSingle",
        "type": "function",
        "stateMutability": "view",
        "inputs": [
            {"name": "tokenIn", "type": "address"},
            {"name": "tokenOut", "type": "address"},
            {"name": "fee", "type": "uint24"},
            {"name": "amountIn", "type": "uint256"},
            {"name": "sqrtPriceLimitX96", "type": "uint160"},
        ],
        "outputs": [
            {"name": "amountOut", "type": "uint256"},
        ],
    }
]

DEFAULT_DEADLINE_BUFFER = 15 * 60


@dataclass(frozen=True)
class ExactInputSingleParams:
    token_in: str
    token_out: str
    fee: int
    recipient: str
    amount_in: int
    amount_out_minimum: int
    deadline: int
    sqrt_price_limit_x96: int = 0

    def as_tuple(self) -> tuple:
        return (
            Web3.to_checksum_address(self.token_in),
            Web3.to_checksum_address(self.token_out),
            self.fee,
            Web3.to_checksum_address(self.recipient),
            self.deadline,
            self.amount_in,
            self.amount_out_minimum,
            self.sqrt_price_limit_x96,
        )


class UniswapV3Router:
    def __init__(
        self,
        web3: Web3,
        router_address: str,
        quoter_address: Optional[str] = None,
    ) -> None:
        self.web3 = web3
        self.address = Web3.to_checksum_address(router_address)
        self.contract = web3.eth.contract(address=self.address, abi=UNISWAP_V3_ROUTER_ABI)
        self.quoter = (
            web3.eth.contract(address=Web3.to_checksum_address(quoter_address), abi=UNISWAP_V3_QUOTER_ABI)
            if quoter_address
            else None
        )

    def quote_exact_input_single(
        self,
        token_in: str,
        token_out: str,
        fee: int,
        amount_in: int,
        sqrt_price_limit_x96: int = 0,
    ) -> int:
        if self.quoter is None:
            raise RuntimeError("No quoter contract configured for Uniswap v3 router")
        return int(
            self.quoter.functions.quoteExactInputSingle(
                Web3.to_checksum_address(token_in),
                Web3.to_checksum_address(token_out),
                fee,
                amount_in,
                sqrt_price_limit_x96,
            ).call()
        )

    def compute_amount_out(
        self,
        token_in: str,
        token_out: str,
        fee: int,
        amount_in: int,
        slippage_bps: int,
        sqrt_price_limit_x96: int = 0,
    ) -> int:
        quoted = self.quote_exact_input_single(token_in, token_out, fee, amount_in, sqrt_price_limit_x96)
        return compute_slippage_adjusted_amount(quoted, slippage_bps)

    def build_exact_input_single_payload(self, params: ExactInputSingleParams) -> dict:
        data = self.contract.encodeABI(fn_name="exactInputSingle", args=[params.as_tuple()])
        return {
            "to": self.address,
            "data": data,
            "value": 0,
            "deadline": params.deadline,
            "amount_out_min": params.amount_out_minimum,
        }

    def prepare_exact_input_single_transaction(
        self,
        account: AccountManager,
        token_in: str,
        token_out: str,
        fee: int,
        amount_in: int,
        slippage_bps: int,
        recipient: str,
        sqrt_price_limit_x96: int = 0,
        deadline: Optional[int] = None,
        auto_gas: bool = True,
        gas_limit: Optional[int] = None,
    ) -> dict:
        deadline_val = deadline or int(time.time()) + DEFAULT_DEADLINE_BUFFER
        min_amount_out = self.compute_amount_out(
            token_in=token_in,
            token_out=token_out,
            fee=fee,
            amount_in=amount_in,
            slippage_bps=slippage_bps,
            sqrt_price_limit_x96=sqrt_price_limit_x96,
        )
        params = ExactInputSingleParams(
            token_in=token_in,
            token_out=token_out,
            fee=fee,
            recipient=recipient,
            amount_in=amount_in,
            amount_out_minimum=min_amount_out,
            deadline=deadline_val,
            sqrt_price_limit_x96=sqrt_price_limit_x96,
        )
        payload = self.build_exact_input_single_payload(params)
        return account.prepare_transaction(
            to=payload["to"],
            data=payload["data"],
            value=payload["value"],
            gas_limit=gas_limit,
            auto_gas=auto_gas,
        )
