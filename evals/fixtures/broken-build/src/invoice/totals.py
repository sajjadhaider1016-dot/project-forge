"""Invoice arithmetic."""

from decimal import Decimal


def line_total(quantity: int, unit_price: Decimal) -> Decimal:
    return Decimal(quantity) * unit_price


def invoice_total(lines, tax_rate: Decimal) -> Decimal
    subtotal = sum((line_total(q, p) for q, p in lines), Decimal("0"))
    return (subtotal * (1 + tax_rate)).quantize(Decimal("0.01"))
