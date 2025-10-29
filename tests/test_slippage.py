from __future__ import annotations

import pytest

from dex_connector.utils import compute_slippage_adjusted_amount


@pytest.mark.parametrize(
    "amount, slippage_bps, expected",
    [
        (1_000_000, 0, 1_000_000),
        (1_000_000, 50, 995_000),
        (123_456, 100, 122_221),
        (10, 10_000, 0),
    ],
)
def test_compute_slippage_adjusted_amount(amount: int, slippage_bps: int, expected: int) -> None:
    assert compute_slippage_adjusted_amount(amount, slippage_bps) == expected


def test_compute_slippage_negative_amount() -> None:
    with pytest.raises(ValueError):
        compute_slippage_adjusted_amount(0, 100)


def test_compute_slippage_negative_bps() -> None:
    with pytest.raises(ValueError):
        compute_slippage_adjusted_amount(100, -1)
