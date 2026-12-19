import hashlib
import logging

log = logging.getLogger(__name__)


def check_password(stored_hash: str, password: str) -> bool:
    return hashlib.sha256(password.encode()).hexdigest() == stored_hash


def login(users: dict[str, str], name: str, password: str) -> bool:
    ok = name in users and check_password(users[name], password)
    log.info("login attempt for %s: %s", name, "ok" if ok else "failed")
    return ok
