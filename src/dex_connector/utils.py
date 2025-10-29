from __future__ import annotations

from decimal import Decimal


def ensure_positive_int(value: int, name: str) -> None:
    if value <= 0:
        raise ValueError(f"{name} must be positive, received {value}")


def compute_slippage_adjusted_amount(amount: int, slippage_bps: int) -> int:
    """Return the minimum amount-out respecting the provided slippage tolerance."""

    ensure_positive_int(amount, "amount")
    if slippage_bps < 0:
        raise ValueError("slippage_bps cannot be negative")

    # Avoid floating point; operate with integers
    numerator = amount * (10_000 - slippage_bps)
    minimum = numerator // 10_000
    return minimum


def percentage_to_bps(percent: float) -> int:
    value = Decimal(str(percent))
    return int(value * Decimal(100))
