# Discovering test tooling

| Evidence | Implies |
|---|---|
| `pyproject.toml` `[tool.pytest.ini_options]`, `pytest.ini`, `conftest.py`, pytest in deps | pytest (`python -m pytest`) |
| `tests/test_*.py` with `unittest.TestCase` and no pytest evidence | unittest (`python -m unittest discover`) |
| `tox.ini` / `noxfile.py` | tox/nox orchestrate envs — check which commands they run |
| `package.json` `scripts.test` | Whatever that script runs (read it: jest, vitest, mocha, node --test, playwright) |
| `jest.config.*`, `vitest.config.*`, `playwright.config.*`, `cypress.config.*` | That tool |
| `go.mod` + `*_test.go` | `go test ./...` |
| `Cargo.toml` | `cargo test` |
| `pom.xml` / `build.gradle` | `mvn test` / `gradle test` (prefer the wrapper `mvnw`/`gradlew` if present) |
| `*.csproj` with test SDK | `dotnet test` |
| `Gemfile` + `spec/` | `bundle exec rspec` |
| `phpunit.xml` | `vendor/bin/phpunit` |
| CI workflow test step | The authoritative command CI uses — prefer it |

`npm test` with body `echo "Error: no test specified" && exit 1` is the npm placeholder, not a test suite.
