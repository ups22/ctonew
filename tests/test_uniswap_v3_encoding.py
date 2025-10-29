from __future__ import annotations

import time

from eth_account import Account

from dex_connector import CHAIN_CONFIGS, DexConnector, compute_slippage_adjusted_amount
from dex_connector.routers.uniswap_v3 import ExactInputSingleParams


def test_uniswap_v3_payload_encoding(eth_connector: DexConnector) -> None:
    router = eth_connector.get_router("uniswap_v3")
    params = ExactInputSingleParams(
        token_in=CHAIN_CONFIGS["ethereum"].token_by_symbol("WETH").address,
        token_out=CHAIN_CONFIGS["ethereum"].token_by_symbol("USDT").address,
        fee=3_000,
        recipient=router.address,
        amount_in=10**18,
        amount_out_minimum=1_800 * 10**6,
        deadline=int(time.time()) + 600,
        sqrt_price_limit_x96=0,
    )

    payload = router.build_exact_input_single_payload(params)
    function, decoded = router.contract.decode_function_input(payload["data"])
    assert function.fn_name == "exactInputSingle"
    inner = decoded["params"]
    assert inner["tokenIn"] == params.as_tuple()[0]
    assert inner["amountOutMinimum"] == params.amount_out_minimum
    assert inner["recipient"] == params.recipient


def test_uniswap_v3_prepare_transaction(monkeypatch, eth_connector: DexConnector) -> None:
    router = eth_connector.get_router("uniswap_v3")
    amount_in = 10**18
    quoted_out = 1_900 * 10**6

    private_key = Account.create().key.hex()
    account = eth_connector.get_account_manager(private_key)

    base_tx = {
        "chainId": eth_connector.chain_config.chain_id,
        "from": account.address,
        "nonce": 3,
        "maxPriorityFeePerGas": eth_connector.web3.to_wei(1, "gwei"),
        "maxFeePerGas": eth_connector.web3.to_wei(2, "gwei"),
        "type": 2,
    }

    monkeypatch.setattr(router, "quote_exact_input_single", lambda *args, **kwargs: quoted_out)
    monkeypatch.setattr(account, "base_transaction", lambda: dict(base_tx))
    monkeypatch.setattr(eth_connector.web3.eth, "estimate_gas", lambda _tx: 180_000)

    tx = router.prepare_exact_input_single_transaction(
        account=account,
        token_in=CHAIN_CONFIGS["ethereum"].token_by_symbol("WETH").address,
        token_out=CHAIN_CONFIGS["ethereum"].token_by_symbol("USDT").address,
        fee=3_000,
        amount_in=amount_in,
        slippage_bps=200,
        recipient=account.address,
    )

    fn, decoded = router.contract.decode_function_input(tx["data"])
    assert fn.fn_name == "exactInputSingle"
    params = decoded["params"]
    expected_min = compute_slippage_adjusted_amount(quoted_out, 200)
    assert params["amountOutMinimum"] == expected_min
    assert tx["to"] == router.address
    assert tx["gas"] == int(180_000 * 1.1)
