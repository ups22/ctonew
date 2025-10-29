from __future__ import annotations

import time

from eth_account import Account
from web3 import Web3

from dex_connector import CHAIN_CONFIGS, DexConnector, compute_slippage_adjusted_amount


def test_uniswap_v2_payload_encoding(eth_connector: DexConnector) -> None:
    router = eth_connector.get_router("uniswap_v2")
    path = [
        CHAIN_CONFIGS["ethereum"].token_by_symbol("WETH").address,
        CHAIN_CONFIGS["ethereum"].token_by_symbol("USDT").address,
    ]
    amount_in = 10**18
    amount_out_min = 1_500 * 10**6
    recipient = Web3.to_checksum_address("0x" + "12" * 20)
    deadline = int(time.time()) + 600

    payload = router.build_swap_exact_tokens_for_tokens_payload(
        amount_in=amount_in,
        amount_out_min=amount_out_min,
        path=path,
        recipient=recipient,
        deadline=deadline,
    )

    function, params = router.contract.decode_function_input(payload["data"])
    assert function.fn_name == "swapExactTokensForTokens"
    assert params["amountIn"] == amount_in
    assert params["amountOutMin"] == amount_out_min
    assert params["path"] == [Web3.to_checksum_address(addr) for addr in path]
    assert params["to"] == recipient
    assert params["deadline"] == deadline


def test_uniswap_v2_prepare_transaction_uses_slippage(monkeypatch, eth_connector: DexConnector) -> None:
    router = eth_connector.get_router("uniswap_v2")
    amount_in = 10**18
    quoted_amount_out = 2_000_000
    path = [
        CHAIN_CONFIGS["ethereum"].token_by_symbol("WETH").address,
        CHAIN_CONFIGS["ethereum"].token_by_symbol("USDT").address,
    ]

    # Patch quote and gas estimation to avoid RPC calls
    monkeypatch.setattr(router, "quote_exact_input", lambda *_args, **_kwargs: [amount_in, quoted_amount_out])
    monkeypatch.setattr(eth_connector.web3.eth, "estimate_gas", lambda _tx: 200_000)

    private_key = Account.create().key.hex()
    account = eth_connector.get_account_manager(private_key)

    base_tx = {
        "chainId": eth_connector.chain_config.chain_id,
        "from": account.address,
        "nonce": 7,
        "gasPrice": eth_connector.web3.to_wei(5, "gwei"),
    }
    monkeypatch.setattr(account, "base_transaction", lambda: dict(base_tx))

    tx = router.prepare_swap_exact_tokens_for_tokens_transaction(
        account=account,
        amount_in=amount_in,
        path=path,
        slippage_bps=100,
        recipient=account.address,
    )

    fn, args = router.contract.decode_function_input(tx["data"])
    assert fn.fn_name == "swapExactTokensForTokens"
    expected_min_out = compute_slippage_adjusted_amount(quoted_amount_out, 100)
    assert args["amountOutMin"] == expected_min_out
    assert tx["to"] == router.address
    assert tx["gas"] == int(200_000 * 1.1)
