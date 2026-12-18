"""Verification states and aggregation rules.

States are never collapsed into a score. NOT_RUN and INCONCLUSIVE can never
produce an aggregate PASS.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum


class Status(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"
    NOT_RUN = "NOT_RUN"
    ERROR = "ERROR"


ALL_STATES = tuple(s.value for s in Status)


class ExitCode:
    OK = 0
    FAIL = 1
    USAGE = 2
    ERROR = 3
    INCONCLUSIVE = 4
    BLOCKED = 5


def aggregate_status(statuses: Iterable[Status | str]) -> Status:
    """Combine check states into one overall state.

    FAIL > ERROR > (INCONCLUSIVE | NOT_RUN) > PASS. An empty input is NOT_RUN.
    """
    seen = {Status(s) for s in statuses}
    if not seen:
        return Status.NOT_RUN
    if Status.FAIL in seen:
        return Status.FAIL
    if Status.ERROR in seen:
        return Status.ERROR
    if Status.INCONCLUSIVE in seen or Status.NOT_RUN in seen:
        return Status.INCONCLUSIVE if Status.PASS in seen or Status.INCONCLUSIVE in seen else Status.NOT_RUN
    return Status.PASS


def exit_code_for(status: Status | str) -> int:
    status = Status(status)
    return {
        Status.PASS: ExitCode.OK,
        Status.FAIL: ExitCode.FAIL,
        Status.ERROR: ExitCode.ERROR,
        Status.INCONCLUSIVE: ExitCode.INCONCLUSIVE,
        Status.NOT_RUN: ExitCode.INCONCLUSIVE,
    }[status]
