<<<<<<< HEAD
def format_amount(amount: float, currency: str) -> str:
    """Format an amount with its currency code, e.g. 'EUR 12.50'."""
    return f"{currency} {amount:.2f}"
=======
def format_amount(amount: float, currency: str) -> str:
    """Format an amount with thousands separators, e.g. '1,234.50'."""
    return f"{amount:,.2f}"
>>>>>>> feature/thousands
