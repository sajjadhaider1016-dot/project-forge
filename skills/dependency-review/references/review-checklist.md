# Dependency review checklist

| Area | Question | Evidence to cite |
|---|---|---|
| Lockfile | Is there a lockfile for every manifest, committed and in sync? | manifest + lockfile paths |
| Ranges | Any `*`, `latest`, or unbounded `>=` ranges? | manifest line |
| Sources | Any git, URL, or path dependencies? | manifest line |
| Install hooks | Any `preinstall`/`install`/`postinstall`, or `setup.py` doing work at import? | file:line |
| Config | Any committed `.env`, `*.pem`, `*.key`, credentials files? | file names only |
| Upgrades | Major bumps, removed packages still imported, lockfile-only changes? | diff hunks |
| Vulnerabilities | Which audit tool ran, with which result? Which did not run? | command + exit code |

Severity guide: committed credentials **critical**; install hook from an
unpinned git/URL source **high**; missing lockfile for an application
**medium**; unbounded range in a library **low**.
