import re

_UNITS = {"h": 3600, "m": 60, "s": 1}


def parse_duration(text: str) -> int:
    """Parse '1h30m', '45m', '30s', '2h' or a bare number of minutes ('90') into seconds.

    Units are case-insensitive and surrounding whitespace is ignored. Raises ValueError for
    anything else.
    """
    text = text.strip().lower()
    if text.isdigit():
        return int(text) * 60
    total = 0
    pos = 0
    for match in re.finditer(r"(\d+)([hms])", text):
        if match.start() != pos:
            break
        total += int(match.group(1)) * _UNITS[match.group(2)]
        pos = match.end()
    if pos == 0 or pos != len(text):
        raise ValueError(f"invalid duration: {text!r}")
    return total
