import logging

log = logging.getLogger("worker")


def start(settings: dict) -> None:
    # BUG: dumps the whole settings dict (including credentials) at DEBUG level.
    log.debug("loaded settings %s", " ".join(f"{k}={v}" for k, v in settings.items()))
