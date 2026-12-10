"""Money helpers. All amounts are Decimal with 2 places (USD); Stripe uses integer cents."""
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def q(value) -> Decimal:
    if isinstance(value, float):
        raise TypeError("Floating point values are not allowed for money")
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def to_cents(value: Decimal) -> int:
    return int((q(value) * 100).to_integral_value(rounding=ROUND_HALF_UP))


def from_cents(cents: int) -> Decimal:
    return q(Decimal(int(cents)) / 100)
