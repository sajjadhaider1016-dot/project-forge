def apply_discount(price: float, percent: float) -> float:
    """Return the price after a percentage discount, rounded to cents.

    ``percent`` is clamped to the range 0..100.
    """
    percent = min(max(percent, 0), 100)
    return round(price * (1 - percent / 100), 2)
