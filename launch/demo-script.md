# 90-second demo recording script

Record in a clean terminal (80–100 columns, large font) with a tool such as asciinema or VHS. Use
only real output; re-record rather than edit.

| Time | Type | Say / caption |
|---|---|---|
| 0:00 | `forgecheck demo create C && cd unrelated-failure` | "A small shop app. CI has been red for weeks." |
| 0:08 | `forgecheck verify . --check test --execute --baseline HEAD` | "One test already fails on main. The regression check says: nothing new." |
| 0:20 | edit `shop/pricing.py`: add a 20% discount (bug) and a test expecting 10% | "Now an agent adds a discount, with a bug." |
| 0:35 | `forgecheck verify . --check test --execute --baseline HEAD` | "Forge names the one new failure and sets aside the old one." |
| 0:48 | fix to 10%; run again | "Fixed: the regression check passes. The old failure is still reported, not hidden." |
| 1:00 | `forgecheck verify . --execute --cmd -- git push origin main` | "And it refuses to push, publish or deploy. Exit 5." |
| 1:10 | `forgecheck report .forge-evidence --release` (after recording evidence) | "Release verdict from evidence only." |
| 1:20 | show the repo URL | "Open source, local, no API key." |

The exact commands and expected output for each step are in
[examples/demos/2-test-verification](../examples/demos/2-test-verification/) and
[examples/demos/5-release-readiness](../examples/demos/5-release-readiness/).
