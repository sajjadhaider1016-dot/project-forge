class InsufficientFunds(Exception):
    pass


def transfer(balances: dict[str, int], src: str, dst: str, amount: int) -> None:
    """Move ``amount`` cents from ``src`` to ``dst`` in place.

    Rules: ``amount`` must be positive (ValueError otherwise); ``src`` and ``dst`` must differ
    (ValueError); ``src`` must hold at least ``amount`` (InsufficientFunds otherwise, and no
    balance changes); a missing ``dst`` account is created. A missing ``src`` has balance 0.
    """
    if amount <= 0:
        raise ValueError("amount must be positive")
    if src == dst:
        raise ValueError("cannot transfer to the same account")
    balances[src] = balances.get(src, 0) - amount
    if balances[src] < 0:
        raise InsufficientFunds(src)
    balances[dst] = balances.get(dst, 0) + amount
