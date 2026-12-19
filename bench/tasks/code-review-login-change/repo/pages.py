def page(items: list, number: int, size: int = 10) -> list:
    """Return page ``number`` (1-based) of ``items``."""
    start = (number - 1) * size
    return items[start:start + size]
