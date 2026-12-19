from distutils.version import LooseVersion


def is_newer(a: str, b: str) -> bool:
    """True when version ``a`` is newer than ``b``."""
    return LooseVersion(a) > LooseVersion(b)


def latest(versions: list[str]) -> str:
    return max(versions, key=LooseVersion)
