from __future__ import annotations

from decimal import Decimal

from dex_connector.erc20 import descale_amount, scale_amount


def test_scale_amount_with_decimal_precision() -> None:
    assert scale_amount(Decimal("1.2345"), 6) == 1_234_500
    assert scale_amount("0.000001", 18) == 1_000


def test_descale_amount_round_trip() -> None:
    base_units = scale_amount("2.5", 18)
    assert descale_amount(base_units, 18) == Decimal("2.5")
