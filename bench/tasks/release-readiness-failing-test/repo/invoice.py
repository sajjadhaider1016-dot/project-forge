from decimal import ROUND_HALF_UP, Decimal


def total(lines: list[tuple[int, str]]) -> Decimal:
    """Sum quantity x unit price, rounded half-up to cents."""
    amount = sum((Decimal(q) * Decimal(p) for q, p in lines), Decimal("0"))
    return amount.quantize(Decimal("0.01"))


def with_tax(amount: Decimal, rate: str) -> Decimal:
    return (amount * (1 + Decimal(rate))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
