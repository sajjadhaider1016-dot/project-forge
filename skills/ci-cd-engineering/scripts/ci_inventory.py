#!/usr/bin/env python3
"""Detect CI providers, list jobs and flag risky pipeline patterns (stdlib, read-only).

Usage: python ci_inventory.py [PATH]
Output: JSON {providers: {name: [files]}, jobs: {file: [names]}, flags: [...]}
Exit code: 0 no high-risk flags, 1 high-risk flags present, 2 bad path.
YAML is scanned line-by-line (no YAML parser needed); job detection is approximate.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PROVIDERS = {
    "github-actions": [".github/workflows/*.yml", ".github/workflows/*.yaml"],
    "gitlab-ci": [".gitlab-ci.yml"],
    "azure-pipelines": ["azure-pipelines.yml"],
    "circleci": [".circleci/config.yml"],
    "jenkins": ["Jenkinsfile"],
    "bitbucket-pipelines": ["bitbucket-pipelines.yml"],
    "travis": [".travis.yml"],
}
RULES = [
    ("high", "pull_request_target trigger (runs with secrets in base context)", re.compile(r"^\s*pull_request_target\s*:")),
    ("high", "remote script piped to a shell", re.compile(r"(curl|wget)[^\n|]*\|\s*(sudo\s+)?(ba)?sh\b")),
    ("high", "secret echoed to log", re.compile(r"echo\s+[^\n]*\$\{\{\s*secrets\.|echo\s+\$\(?[A-Z_]*(TOKEN|SECRET|PASSWORD)")),
    ("medium", "failure masked (continue-on-error / allow_failure / || true)",
     re.compile(r"continue-on-error:\s*true|allow_failure:\s*true|\|\|\s*true\b")),
    ("medium", "write-all token permissions", re.compile(r"permissions:\s*write-all")),
    ("medium", "untrusted event data interpolated into a script",
     re.compile(r"\$\{\{\s*github\.event\.(pull_request\.(title|body|head\.ref)|issue\.(title|body)|comment\.body)")),
    ("low", "third-party action not pinned to a commit SHA",
     re.compile(r"uses:\s*(?!\./)(?!actions/)[\w.\-]+/[\w.\-/]+@(?![0-9a-f]{40}\b)\S+")),
    ("low", "container image without tag or digest", re.compile(r"^\s*image:\s*[\w./\-]+\s*$")),
]


def jobs_for(provider: str, text: str) -> list[str]:
    if provider == "github-actions":
        m = re.search(r"^jobs:\s*$", text, re.M)
        return re.findall(r"^  ([A-Za-z0-9_\-]+):\s*$", text[m.end():], re.M) if m else []
    if provider == "gitlab-ci":
        reserved = {"stages", "variables", "include", "default", "workflow", "image", "services", "cache", "before_script", "after_script"}
        return [j for j in re.findall(r"^([A-Za-z0-9_.\-][^:\s]*):\s*$", text, re.M) if j not in reserved and not j.startswith(".")]
    if provider == "jenkins":
        return re.findall(r"stage\s*\(\s*['\"]([^'\"]+)['\"]", text)
    return re.findall(r"^\s*-?\s*(?:job|stage):\s*([A-Za-z0-9_\-]+)", text, re.M)


def main() -> int:
    if any(a in {"-h", "--help"} for a in sys.argv[1:]):
        print((__doc__ or "").strip())
        return 0
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    if not root.is_dir():
        print(json.dumps({"error": f"not a directory: {root}"}))
        return 2
    providers, jobs, flags = {}, {}, []
    for name, globs in PROVIDERS.items():
        files = sorted({p for g in globs for p in root.glob(g) if p.is_file()})
        if not files:
            continue
        providers[name] = [f.relative_to(root).as_posix() for f in files]
        for f in files:
            rel = f.relative_to(root).as_posix()
            text = f.read_text(encoding="utf-8", errors="replace")
            jobs[rel] = jobs_for(name, text)
            for i, line in enumerate(text.splitlines(), 1):
                for sev, title, rx in RULES:
                    if rx.search(line):
                        flags.append({"severity": sev, "file": rel, "line": i, "issue": title})
    print(json.dumps({"providers": providers, "jobs": jobs, "flags": flags,
                      "note": "Static, line-based scan. Includes/templates and runtime behaviour are not evaluated."}, indent=2))
    return 1 if any(f["severity"] == "high" for f in flags) else 0


if __name__ == "__main__":
    raise SystemExit(main())
