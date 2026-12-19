"""Compare test failures against a baseline to separate regressions from pre-existing failures.

The baseline is a snapshot of a git ref (default ``HEAD``) exported with
``git archive`` into a temporary directory. The working tree, index and
branches are never touched. Untracked and ignored files (virtual
environments, ``node_modules``, build outputs) are not in the snapshot, so a
baseline run can fail for reasons the working tree does not have; that is
reported, not hidden.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from forge.pathsearch import which as safe_which
from forge.states import Status

_REF = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._/@{}\-]*(?:[~^]\d*)*")


class BaselineError(Exception):
    pass


def failure_ids(tests: dict[str, Any] | None) -> set[str] | None:
    """Failing test identifiers, or None when the list is unknown or incomplete."""
    if not tests:
        return None
    ids = set(tests.get("failures") or [])
    expected = int(tests.get("failed", 0)) + int(tests.get("errors", 0))
    if expected and len(ids) < expected:
        return None
    return ids


def _safe_members(tar: tarfile.TarFile, dest: Path) -> Iterator[tarfile.TarInfo]:
    root = dest.resolve()
    for m in tar.getmembers():
        if m.issym() or m.islnk() or m.isdev():
            continue  # links and devices are skipped: they could point outside the snapshot
        target = (dest / m.name).resolve()
        if target != root and root not in target.parents:
            raise BaselineError(f"archive member escapes the snapshot directory: {m.name}")
        yield m


@contextmanager
def snapshot(repo: Path, ref: str = "HEAD", timeout: float = 120) -> Iterator[Path]:
    """Export ``ref`` of ``repo`` into a temporary directory (read-only for the repo)."""
    if not _REF.fullmatch(ref) or ".." in ref:
        raise BaselineError(f"invalid git ref: {ref!r}")
    git = safe_which("git")
    if git is None:
        raise BaselineError("git is not installed; a baseline needs git")
    tmp = Path(tempfile.mkdtemp(prefix="forge-baseline-"))
    try:
        archive = tmp / "snapshot.tar"
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        res = subprocess.run(
            [git, "archive", "--format=tar", "-o", str(archive), ref],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
            check=False,
        )
        if res.returncode != 0:
            raise BaselineError(f"git archive {ref} failed: {res.stderr.strip()[:300]}")
        dest = tmp / repo.name
        dest.mkdir()
        with tarfile.open(archive) as tar:
            members = list(_safe_members(tar, dest))
            if hasattr(tarfile, "data_filter"):
                tar.extractall(dest, members=members, filter="data")
            else:  # Python < 3.11.4: members were validated above
                tar.extractall(dest, members=members)  # noqa: S202
        archive.unlink()
        yield dest
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def compare(base: dict[str, Any] | None, current: dict[str, Any] | None) -> dict[str, Any]:
    """Classify failures. Status: PASS no new failures, FAIL new failures, INCONCLUSIVE unknown."""
    result: dict[str, Any] = {
        "new_failures": [],
        "pre_existing": [],
        "fixed": [],
        "unconfirmed": [],
        "status": Status.INCONCLUSIVE.value,
    }
    if current is None:
        result["detail"] = "no parsed test results for the working tree"
        return result
    if base is None:
        result["detail"] = "no parsed test results for the baseline"
        return result
    cur, old = failure_ids(current), failure_ids(base)
    if cur is None or old is None:
        which = "working tree" if cur is None else "baseline"
        result["detail"] = f"failing test names for the {which} are unknown or incomplete; cannot attribute failures"
        return result
    result["new_failures"] = sorted(cur - old)
    result["pre_existing"] = sorted(cur & old)
    gone = sorted(old - cur)
    # A failing test can stop failing because it was fixed, or because it was skipped, deleted or no
    # longer collected. Only call it fixed when the run gives no sign of the second explanation.
    lost = _ran(base) - _ran(current)
    more_skips = int(current.get("skipped", 0)) - int(base.get("skipped", 0))
    if gone and (lost > 0 or more_skips > 0):
        result["fixed"] = []
        result["unconfirmed"] = gone
        why = []
        if more_skips > 0:
            why.append(f"{more_skips} more skipped")
        if lost > 0:
            why.append(f"{lost} fewer tests ran")
        unconfirmed = (
            f"{len(gone)} test(s) that failed at the baseline no longer fail while {' and '.join(why)} than at the "
            "baseline, so they may have been skipped or removed rather than fixed"
        )
    else:
        result["fixed"] = gone
        result["unconfirmed"] = []
        unconfirmed = ""
    if result["new_failures"]:
        result["status"] = Status.FAIL.value
        result["detail"] = f"{len(result['new_failures'])} new failure(s) not present in the baseline"
        if unconfirmed:
            result["detail"] += "; " + unconfirmed
    elif unconfirmed:
        result["status"] = Status.INCONCLUSIVE.value
        result["detail"] = f"no new failures, but {unconfirmed}"
    else:
        result["status"] = Status.PASS.value
        result["detail"] = (
            f"no new failures; {len(result['pre_existing'])} pre-existing, {len(result['fixed'])} fixed since baseline"
        )
    return result


def _ran(tests: dict[str, Any]) -> int:
    """Tests that actually executed (passed, failed or errored), excluding skipped ones."""
    return int(tests.get("passed", 0)) + int(tests.get("failed", 0)) + int(tests.get("errors", 0))
