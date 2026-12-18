# CI provider adapters

| Provider | Files | Jobs/stages | Secrets | Caching | Deploy gating | Local validation |
|---|---|---|---|---|---|---|
| GitHub Actions | `.github/workflows/*.yml` | `jobs.<id>`, `needs`, `strategy.matrix` | `${{ secrets.X }}`, `permissions:` | `actions/cache`, setup-* cache inputs | `environment:` with protection rules; `if:` on refs | `actionlint` (if installed) |
| GitLab CI | `.gitlab-ci.yml` (+ `include:`) | `stages:`, job keys, `needs:` | CI/CD variables (masked/protected) | `cache:` with `key: files:` | `rules:`, `when: manual`, `environment:` | GitLab CI Lint API (network) |
| Azure Pipelines | `azure-pipelines.yml` | `stages/jobs/steps` | variable groups, `$(VAR)` | `Cache@2` | environments + approvals | none offline |
| CircleCI | `.circleci/config.yml` | `workflows`, `jobs` | contexts, project env vars | `save_cache/restore_cache` | workflow filters, approval jobs | `circleci config validate` (CLI) |
| Jenkins | `Jenkinsfile` | `stages { stage {} }` | credentials binding | workspace/stash | `input` step, `when { branch }` | Jenkins linter (server) |
| Bitbucket Pipelines | `bitbucket-pipelines.yml` | `pipelines.branches/pull-requests` | repository/deployment variables | `caches:` | `deployment:`, `trigger: manual` | none offline |
| Travis CI | `.travis.yml` | `jobs`, `stages` | encrypted env | `cache:` | `deploy:` conditions | none offline |

Always read the actual file; providers allow includes/templates that change behaviour.
