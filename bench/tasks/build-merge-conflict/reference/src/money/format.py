def format_amount(amount: float, currency: str) -> str:
    """Format an amount with its currency code and thousands separators, e.g. 'USD 1,234.50'."""
    return f"{currency} {amount:,.2f}"
