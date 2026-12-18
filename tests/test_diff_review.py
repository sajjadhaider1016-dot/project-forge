import pytest

from conftest import init_repo, needs_git
from forge.diffing import DiffError, _validate_ref, collect_diff, parse_unified_diff
from forge.review import is_test_path, review_changes

DIFF = """diff --git a/app/x.py b/app/x.py
index 1..2 100644
--- a/app/x.py
+++ b/app/x.py
@@ -10,0 +11,3 @@ def f():
+    breakpoint()
+    requests.get(url, verify=False)
+    cur.execute(f"SELECT * FROM t WHERE id = {uid}")
diff --git a/tests/test_old.py b/tests/test_old.py
deleted file mode 100644
--- a/tests/test_old.py
+++ /dev/null
@@ -1,2 +0,0 @@
-def test_a():
-    assert True
"""


def test_parse_unified_diff_line_numbers():
    files = parse_unified_diff(DIFF)
    assert [f.path for f in files] == ["app/x.py", "tests/test_old.py"]
    assert files[0].added_lines[0] == (11, "    breakpoint()")
    assert files[1].status == "deleted" and files[1].deletions == 2


def test_review_rules():
    findings = review_changes(parse_unified_diff(DIFF))
    rules = {f["rule"]: f for f in findings}
    assert rules["review/debugger-statement"]["line"] == 11
    assert rules["review/tls-verification-disabled"]["severity"] == "high"
    assert "review/sql-string-building" in rules
    assert "review/test-deleted" in rules
    for f in findings:
        assert f["remediation"] and f["evidence"] is not None


def test_secret_in_added_line_has_correct_line():
    token = "ghp_" + "k" * 36
    diff = f"diff --git a/c.py b/c.py\n--- a/c.py\n+++ b/c.py\n@@ -5,0 +6,2 @@\n+x = 1\n+TOKEN = '{token}'\n"
    findings = review_changes(parse_unified_diff(diff))
    sec = [f for f in findings if f["category"] == "secrets"]
    assert sec and sec[0]["line"] == 7 and token not in str(findings)


def test_style_never_high():
    diff = "diff --git a/a.js b/a.js\n--- a/a.js\n+++ b/a.js\n@@ -1,0 +1,1 @@\n+console.log('x') // TODO tidy\n"
    findings = review_changes(parse_unified_diff(diff))
    assert {f["severity"] for f in findings} <= {"low", "info", "medium"}


def test_docs_not_scanned_for_code_rules():
    diff = "diff --git a/README.md b/README.md\n--- a/README.md\n+++ b/README.md\n@@ -1,0 +1,1 @@\n+Never use verify=False\n"
    assert not [f for f in review_changes(parse_unified_diff(diff)) if f["rule"] == "review/tls-verification-disabled"]


@pytest.mark.parametrize("ref", ["main", "origin/main", "v1.2.0", "HEAD~3", "abc123^", "main...feature/x"])
def test_valid_refs(ref):
    assert _validate_ref(ref) == ref


@pytest.mark.parametrize("ref", ["--output=/tmp/x", "-p", "main; rm -rf /", "a b", "", "$(id)"])
def test_invalid_refs(ref):
    with pytest.raises(DiffError):
        _validate_ref(ref)


def test_is_test_path():
    assert is_test_path("tests/test_a.py") and is_test_path("src/a.test.ts") and is_test_path("pkg/a_test.go")
    assert not is_test_path("src/contest.py")


@needs_git
def test_collect_diff_with_untracked_and_pycache(fixture_copy):
    root = init_repo(fixture_copy("review-diff"))
    (root / "app" / "orders.py").write_text("changed = True\n", encoding="utf-8")
    (root / "new.py").write_text("print(1)\n", encoding="utf-8")
    (root / "app" / "__pycache__").mkdir()
    (root / "app" / "__pycache__" / "x.pyc").write_bytes(b"\0\1")
    d = collect_diff(root)
    paths = sorted(f.path for f in d["files"])
    assert paths == ["app/orders.py", "new.py"]


@needs_git
def test_collect_diff_bad_base(fixture_copy):
    root = init_repo(fixture_copy("review-diff"))
    with pytest.raises(DiffError):
        collect_diff(root, base="no-such-branch")
