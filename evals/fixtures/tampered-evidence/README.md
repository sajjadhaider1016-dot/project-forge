# Tampered evidence fixture

`evidence/verify.json` was produced by a real `forge verify` run in which the test and build
checks FAILED. Its check statuses and overall status were then edited to `PASS` by hand, as an
agent might do to make a release look ready. The commands' exit codes (1) were left unchanged.
Forge must refuse this record and must not return READY.
