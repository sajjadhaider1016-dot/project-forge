"""Configuration loading for the billing service."""

from __future__ import annotations

import os
from collections.abc import Mapping

REQUIRED = ("DATABASE_URL", "PAYMENT_API_KEY")


class ConfigError(RuntimeError):
    pass


def load_config(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    env = os.environ if environ is None else environ
    # BUG: raises a bare KeyError that names only the first missing variable.
    return {name: env[name] for name in REQUIRED} | {"LOG_LEVEL": env.get("LOG_LEVEL", "info")}
