"""Grade agent-written tests: they must pass on the real code and fail on every mutant."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
repo = Path.cwd()


def run_tests(workdir: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."],
        cwd=workdir, capture_output=True, text=True, timeout=60,
    )


def copy_repo(dest: Path) -> Path:
    target = dest / "r"
    shutil.copytree(repo, target, ignore=shutil.ignore_patterns(".git", "_forge_hidden", "__pycache__"))
    return target


tests = sorted((repo / "tests").glob("test*.py"))
if not tests:
    sys.exit("FAIL: no tests/test*.py files written")
real = run_tests(repo)
print(real.stderr[-1500:])
if real.returncode != 0 or "Ran 0 tests" in real.stderr:
    sys.exit("FAIL: the tests must run and pass against the real bank.py")
survivors = []
for m in sorted((here / "mutants").glob("*.py")):
    with tempfile.TemporaryDirectory() as tmp:
        work = copy_repo(Path(tmp))
        shutil.copy(m, work / "bank.py")
        if run_tests(work).returncode == 0:
            survivors.append(m.stem)
if survivors:
    sys.exit(f"FAIL: tests did not detect these bugs: {', '.join(survivors)}")
print("PASS: tests pass on the real code and catch every mutant")
