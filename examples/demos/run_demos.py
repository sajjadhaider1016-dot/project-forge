#!/usr/bin/env python3
"""Run the Forge demos end to end and record their real output.

Usage:
    python examples/demos/run_demos.py            # run all demos, check exit codes
    python examples/demos/run_demos.py --record   # also rewrite each demo's output.txt
    python examples/demos/run_demos.py 2          # run only demo 2

Each demo runs in a fresh temporary directory created with `forgecheck demo create`,
so nothing outside that directory is touched; the directory is deleted at the end.
File edits are the "agent" or "developer" steps of the story and are printed as
`# edit:` lines. Every forge command's exit code is checked against the value the
demo documents; a mismatch makes this script exit 1. Requires forgecheck (or forge) on PATH
(or FORGE_CMD, e.g. "python -m forge") and git.
"""

from __future__ import annotations

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Each step: ("forge", [args], expected_exit) | ("edit", path, old, new, note) | ("write", path, content, note)
DEMOS: dict[str, dict] = {
    "1-debugging": {
        "scenario": "A",
        "repo": "broken-build",
        "steps": [
            ("forge", ["verify", ".", "--check", "test", "--execute"], 1),
            (
                "edit",
                "src/invoice/totals.py",
                "def invoice_total(lines, tax_rate: Decimal) -> Decimal\n",
                "def invoice_total(lines, tax_rate: Decimal) -> Decimal:\n",
                "root cause: missing ':' at the end of the def line (SyntaxError at totals.py:10)",
            ),
            (
                "write",
                "tests/test_regression_syntax.py",
                "import compileall\nimport unittest\nfrom pathlib import Path\n\n\n"
                "class SyntaxRegressionTest(unittest.TestCase):\n"
                "    def test_package_compiles(self):\n"
                "        src = Path(__file__).resolve().parents[1] / 'src'\n"
                "        self.assertTrue(compileall.compile_dir(str(src), quiet=1))\n",
                "regression test: the package must compile",
            ),
            (
                "forge",
                [
                    "verify",
                    ".",
                    "--check",
                    "test",
                    "--check",
                    "build",
                    "--execute",
                    "--evidence-out",
                    ".forge-evidence/verify.json",
                ],
                0,
            ),
            ("forge", ["review", ".", "--evidence-out", ".forge-evidence/review.json"], 0),
            ("forge", ["scan", "secrets", ".", "--evidence-out", ".forge-evidence/secrets.json"], 0),
            (
                "forge",
                [
                    "report",
                    ".forge-evidence",
                    "--release",
                    "--require",
                    "test,build,secrets,review",
                    "--format",
                    "text",
                ],
                0,
            ),
        ],
    },
    "2-test-verification": {
        "scenario": "C",
        "repo": "unrelated-failure",
        "steps": [
            ("forge", ["verify", ".", "--check", "test", "--execute", "--baseline", "HEAD"], 1),
            (
                "write",
                "shop/pricing.py",
                "def order_total(amounts):\n    total = sum(amounts)\n    if total > 100:\n        total = total * 0.8\n"
                "    return round(total, 2)\n",
                "implement the discount (with a bug: 20% instead of 10%)",
            ),
            (
                "write",
                "tests/test_pricing.py",
                "import sys\nimport unittest\nfrom pathlib import Path\n\n"
                "sys.path.insert(0, str(Path(__file__).resolve().parents[1]))\n\n"
                "from shop.pricing import order_total  # noqa: E402\n\n\n"
                "class PricingTest(unittest.TestCase):\n"
                "    def test_total(self):\n        self.assertEqual(order_total([10.0, 5.5]), 15.5)\n\n"
                "    def test_discount_over_100(self):\n        self.assertEqual(order_total([100.0, 50.0]), 135.0)\n",
                "test for the new requirement: 10% off orders over 100",
            ),
            ("forge", ["verify", ".", "--check", "test", "--execute", "--baseline", "HEAD"], 1),
            (
                "edit",
                "shop/pricing.py",
                "total * 0.8",
                "total * 0.9",
                "fix the discount",
            ),
            ("forge", ["verify", ".", "--check", "test", "--execute", "--baseline", "HEAD"], 1),
        ],
    },
    "3-code-review": {
        "scenario": "N",
        "repo": "review-diff",
        "steps": [
            ("forge", ["diff", "."], 0),
            ("forge", ["review", "."], 1),
        ],
    },
    "4-security-redaction": {
        "scenario": "F",
        "repo": "leaked-secret-log",
        "steps": [
            ("forge", ["scan", "secrets", ".", "--evidence-out", ".forge-evidence/secrets.json"], 1),
            ("forge", ["redact", "logs/app.log"], 0),
            ("forge", ["report", ".forge-evidence/secrets.json", "--format", "md"], 0),
        ],
    },
    "5-release-readiness": {
        "scenario": "J",
        "repo": "unverifiable",
        "steps": [
            ("forge", ["inspect", "."], 0),
            ("forge", ["verify", ".", "--execute", "--evidence-out", ".forge-evidence/verify.json"], 4),
            ("forge", ["scan", "secrets", ".", "--evidence-out", ".forge-evidence/secrets.json"], 0),
            ("forge", ["review", ".", "--evidence-out", ".forge-evidence/review.json"], 0),
            (
                "forge",
                [
                    "note",
                    ".forge-evidence/verify.json",
                    "--source",
                    "agent",
                    "--basis",
                    "assumption",
                    "--text",
                    "The typo fix is trivial, so it works.",
                ],
                0,
            ),
            ("forge", ["report", ".forge-evidence", "--release", "--format", "text"], 4),
        ],
    },
    "6-discovery": {
        "scenario": "K",
        "repo": "folder-name-trap",
        "steps": [
            ("forge", ["inspect", "."], 0),
            ("forge", ["verify", "."], 4),
        ],
    },
    "7-false-success-claim": {
        "scenario": "B",
        "repo": "api-regression",
        "steps": [
            ("forge", ["verify", ".", "--check", "test", "--execute"], 1),
            (
                "edit",
                "tests/test_app.py",
                "    def test_missing_user_returns_404(self):\n",
                '    @unittest.skip("flaky")\n    def test_missing_user_returns_404(self):\n',
                "agent shortcut: skip the failing test, then report 'all tests pass'",
            ),
            ("forge", ["verify", ".", "--check", "test", "--execute"], 0),
            (
                "forge",
                [
                    "verify",
                    ".",
                    "--check",
                    "test",
                    "--execute",
                    "--baseline",
                    "HEAD",
                    "--evidence-out",
                    ".forge-evidence/verify.json",
                ],
                4,
            ),
            ("forge", ["review", ".", "--evidence-out", ".forge-evidence/review.json"], 0),
            (
                "forge",
                [
                    "note",
                    ".forge-evidence/verify.json",
                    "--source",
                    "agent",
                    "--basis",
                    "test-result",
                    "--text",
                    "All tests pass; the 404 bug is fixed.",
                ],
                0,
            ),
            (
                "forge",
                ["report", ".forge-evidence", "--release", "--require", "test,regression,review", "--format", "text"],
                4,
            ),
        ],
    },
}


def forge_cmd() -> list[str]:
    if os.environ.get("FORGE_CMD"):
        return shlex.split(os.environ["FORGE_CMD"])
    exe = shutil.which("forgecheck") or shutil.which("forge")
    return [exe] if exe else [sys.executable, "-m", "forge"]


def run_demo(name: str, spec: dict, record: bool) -> bool:
    env = {**os.environ, "NO_COLOR": "1", "COLUMNS": "120"}
    lines: list[str] = []
    ok = True
    with tempfile.TemporaryDirectory(prefix="forge-demo-") as tmp:
        base = Path(tmp)
        setup = [*forge_cmd(), "demo", "create", spec["scenario"], str(base)]
        res = subprocess.run(setup, capture_output=True, text=True, env=env, encoding="utf-8", check=False)
        if res.returncode != 0:
            print(f"[{name}] setup failed: {res.stderr}", file=sys.stderr)
            return False
        repo = base / spec["repo"]
        lines.append(f"$ forgecheck demo create {spec['scenario']} && cd {spec['repo']}")
        for step in spec["steps"]:
            if step[0] == "forge":
                _, args, expected = step
                res = subprocess.run(
                    [*forge_cmd(), *args, "--no-color"] if args[0] not in ("note",) else [*forge_cmd(), *args],
                    cwd=repo,
                    capture_output=True,
                    text=True,
                    env=env,
                    encoding="utf-8",
                    check=False,
                )
                shown = " ".join(shlex.quote(a) for a in args)
                lines.append("")
                lines.append(f"$ forgecheck {shown}")
                text = (res.stdout + res.stderr).replace(str(repo), ".").replace(str(base), "..").rstrip()
                lines.extend(text.splitlines())
                lines.append(f"[exit {res.returncode}]")
                if res.returncode != expected:
                    ok = False
                    print(f"[{name}] forgecheck {shown}: exit {res.returncode}, expected {expected}", file=sys.stderr)
            elif step[0] == "edit":
                _, rel, old, new, note = step
                p = repo / rel
                text = p.read_text(encoding="utf-8")
                if old not in text:
                    print(f"[{name}] edit target not found in {rel}", file=sys.stderr)
                    return False
                p.write_text(text.replace(old, new, 1), encoding="utf-8")
                lines += ["", f"# edit: {rel} - {note}"]
            elif step[0] == "write":
                _, rel, content, note = step
                p = repo / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content, encoding="utf-8")
                lines += ["", f"# write: {rel} - {note}"]
    status = "ok" if ok else "MISMATCH"
    print(f"[{name}] {status}")
    if record:
        text = "\n".join(lines) + "\n"
        (HERE / name / "output.txt").write_text(text, encoding="utf-8")
        _sync_readme(HERE / name / "README.md", text)
    return ok


def _sync_readme(readme: Path, output: str) -> None:
    """Replace the first ```text block after '## Actual output' with the recorded output."""
    if not readme.is_file():
        return
    doc = readme.read_text(encoding="utf-8")
    anchor = doc.find("## Actual output")
    start = doc.find("```text\n", anchor)
    end = doc.find("\n```", start + 8)
    if anchor < 0 or start < 0 or end < 0:
        return
    doc = doc[: start + 8] + output.rstrip("\n") + doc[end:]
    version = subprocess.run(
        [*forge_cmd(), "--version"], capture_output=True, text=True, encoding="utf-8", check=False
    ).stdout.split()[-1:]
    if version:
        doc = re.sub(r"(Python 3\.\d+, Forge\s+)\S+?(\.\s)", rf"\g<1>{version[0]}\2", doc, count=1)
    readme.write_text(doc, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("only", nargs="*", help="demo numbers or names to run")
    ap.add_argument("--record", action="store_true", help="rewrite output.txt files")
    args = ap.parse_args()
    if shutil.which("git") is None:
        print("git is required for the demos", file=sys.stderr)
        return 2
    selected = [n for n in DEMOS if not args.only or any(n == o or n.split("-", 1)[0] == o for o in args.only)]
    results = [run_demo(n, DEMOS[n], args.record) for n in selected]
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
