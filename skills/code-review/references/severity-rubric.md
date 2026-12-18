# Severity rubric

| Severity | Definition | Examples |
|---|---|---|
| critical | Exploitable security issue, data loss/corruption, or outage on a common path; must block merge | Committed live credential; auth bypass; DROP without guard; migration that deletes data |
| high | Likely incorrect behaviour for real users, or a security weakness needing specific conditions | Wrong result for common input; missing authZ check on admin endpoint; TLS verification disabled |
| medium | Edge-case bug, missing error handling, missing tests for changed logic, notable performance risk | Unhandled empty list; no timeout on HTTP call; feature without tests |
| low | Maintainability or minor robustness issue | Duplicated helper; unclear naming; debug log left in |
| info / nit | Optional suggestions, style, questions | Formatting preferences; alternative idiom |

Rules: severity reflects impact × likelihood with evidence. Uncertain findings are phrased as questions and capped at medium. Style is never above low.
