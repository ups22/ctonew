from __future__ import annotations

from decimal import Decimal

from dex_connector import CHAIN_CONFIGS, DexConnector


def test_fetch_spot_quote_uniswap_v3(monkeypatch, eth_connector: DexConnector) -> None:
    router = eth_connector.get_router("uniswap_v3")
    quoted_amount_out = 1_750 * 10**6
    monkeypatch.setattr(router, "quote_exact_input_single", lambda *args, **kwargs: quoted_amount_out)

    quote = eth_connector.fetch_spot_quote("WETH", "USDT", amount=Decimal("1"))

    assert quote["dex"] == "uniswap_v3"
    assert quote["amount_out"] == quoted_amount_out
    assert quote["amount_in"] == 10**18
    assert quote["amount_out_decimal"] == Decimal("1750")
    assert quote["price"] == Decimal(quoted_amount_out) / Decimal(10**18)


def test_fetch_spot_quote_pancakeswap(monkeypatch, bnb_connector: DexConnector) -> None:
    router = bnb_connector.get_router("pancakeswap_v2")
    base_token = CHAIN_CONFIGS["bnb"].token_by_symbol("WBNB").address
    quote_token = CHAIN_CONFIGS["bnb"].token_by_symbol("USDT").address

    def fake_quote(amount_in: int, path: list[str]):
        assert path == [base_token, quote_token]
        return [amount_in, amount_in * 250]

    monkeypatch.setattr(router, "quote_exact_input", fake_quote)

    quote = bnb_connector.fetch_spot_quote("WBNB", "USDT", amount=Decimal("2"))

    assert quote["dex"] == "pancakeswap_v2"
    assert quote["amount_in"] == 2 * 10**18
    assert quote["amount_out"] == 2 * 10**18 * 250
    assert quote["amount_out_decimal"] == Decimal("500")
    assert quote["price"] == Decimal(250)
