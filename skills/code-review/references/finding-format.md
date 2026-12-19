# Review report format

```
Verdict: request changes | approve with comments | approve
Scope: <base>..<head>, <n> files, +<a> −<d>. Not reviewed: <generated/binary/out-of-scope>
Automated checks: forgecheck review (<n> findings; <confirmed>/<dismissed with reason>)

Findings
SEVERITY path:line — <issue>
  Impact: <why it matters>
  Evidence: <repro / code path / test run>
  Fix: <concrete remediation>

Questions
- <uncertain items>

Suggested verification
- <commands/tests to run>
```
