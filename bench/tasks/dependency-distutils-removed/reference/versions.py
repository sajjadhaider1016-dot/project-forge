import re

_VERSION = re.compile(r"^(\d+(?:\.\d+)*)(?:(a|b|rc)(\d+))?$")
_PRE_RANK = {"a": 0, "b": 1, "rc": 2}


def _key(version: str) -> tuple:
    match = _VERSION.match(version.strip())
    if not match:
        raise ValueError(f"unsupported version: {version!r}")
    release = [int(p) for p in match.group(1).split(".")]
    while len(release) > 1 and release[-1] == 0:
        release.pop()
    pre = (_PRE_RANK[match.group(2)], int(match.group(3))) if match.group(2) else (3, 0)
    return (tuple(release), pre)


def is_newer(a: str, b: str) -> bool:
    """True when version ``a`` is newer than ``b``."""
    return _key(a) > _key(b)


def latest(versions: list[str]) -> str:
    return max(versions, key=_key)
