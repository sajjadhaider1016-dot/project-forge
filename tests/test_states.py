import pytest

from forge.states import ExitCode, Status, aggregate_status, exit_code_for


@pytest.mark.parametrize(
    ("states", "expected"),
    [
        ([], Status.NOT_RUN),
        (["PASS"], Status.PASS),
        (["PASS", "PASS"], Status.PASS),
        (["PASS", "NOT_RUN"], Status.INCONCLUSIVE),
        (["NOT_RUN"], Status.NOT_RUN),
        (["NOT_RUN", "NOT_RUN"], Status.NOT_RUN),
        (["INCONCLUSIVE"], Status.INCONCLUSIVE),
        (["PASS", "ERROR"], Status.ERROR),
        (["ERROR", "FAIL"], Status.FAIL),
        (["PASS", "FAIL", "NOT_RUN"], Status.FAIL),
    ],
)
def test_aggregate(states, expected):
    assert aggregate_status(states) == expected


def test_skipped_never_counts_as_pass():
    assert aggregate_status(["PASS"] * 10 + ["NOT_RUN"]) != Status.PASS


def test_exit_codes():
    assert exit_code_for("PASS") == ExitCode.OK
    assert exit_code_for("FAIL") == ExitCode.FAIL
    assert exit_code_for("ERROR") == ExitCode.ERROR
    assert exit_code_for("NOT_RUN") == ExitCode.INCONCLUSIVE
    assert exit_code_for("INCONCLUSIVE") == ExitCode.INCONCLUSIVE


def test_unknown_state_rejected():
    with pytest.raises(ValueError):
        aggregate_status(["SKIPPED"])
