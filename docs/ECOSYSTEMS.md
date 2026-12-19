# Supported ecosystems

`forgecheck inspect` detects languages from file extensions and frameworks only from manifest or
configuration evidence (a folder called `react/` is not evidence of React). `forgecheck verify`
discovers commands from each ecosystem's own conventions and records where each came from:

- **tool-convention**: Forge built the command from the standard tool invocation
  (`go test ./...`). It still runs project code.
- **repository-script**: the command is defined by a repository file (npm scripts, Makefile
  targets, Gradle/Maven wrappers, `composer test`). Running it needs `--allow-repo-scripts`
  as well as `--execute`.

When nothing reliable is found, Forge says so and the check is `NOT_RUN`; it never guesses.

| Ecosystem | Evidence | Test | Build | Lint / typecheck | Status |
|---|---|---|---|---|---|
| Python | `pyproject.toml`, `setup.py`, `pytest.ini`, `conftest.py`, `test_*.py` | `python -m pytest -q`, else `python -m unittest discover` | `python -m compileall -q` (syntax check, not packaging) | `ruff check .`, `mypy` when configured | Executed in CI and demos |
| JavaScript / TypeScript | `package.json` scripts, lockfile picks npm/pnpm/yarn/bun | `test` script (the npm placeholder is ignored) | `build` script | `lint`, `typecheck`/`type-check`/`tsc`/`check` scripts; `npx --no-install tsc --noEmit` when `tsconfig.json` exists and no script does | Discovery tested |
| Go | `go.mod` | `go test ./...` | `go build ./...` | `go vet ./...` | Discovery tested; output parser tested |
| Rust | `Cargo.toml` | `cargo test` | `cargo build` | `cargo clippy --all-targets` (needs the clippy component) | Discovery tested; output parser tested |
| Java / Kotlin | `pom.xml`, `build.gradle(.kts)` | `mvnw`/`mvn -B test`, `gradlew`/`gradle test` | | | Discovery tested |
| C# / .NET | `*.sln`, `*.csproj` | `dotnet test` | `dotnet build` | | Discovery tested |
| C / C++ | `CMakeLists.txt` with a configured `build/`, `Makefile` targets | `ctest --test-dir build --output-on-failure`, `make test` | `cmake --build build`, `make build` | `make lint` | Discovery tested. An unconfigured CMake project is reported, not configured for you |
| Ruby | `Gemfile` + `spec/`, or `Rakefile` + `test/` | `bundle exec rspec`, `bundle exec rake test` | | | Discovery tested |
| PHP | `composer.json` + `phpunit.xml`, or a `test` script | `vendor/bin/phpunit`, `composer test` | | | Discovery tested |
| Swift | `Package.swift` | `swift test` | `swift build` | | Discovery tested |
| Dart / Flutter | `pubspec.yaml` (Flutter when it depends on the Flutter SDK) | `dart test` / `flutter test` (when `test/` exists) | | `dart analyze` / `flutter analyze` | Discovery tested |
| Terraform | `*.tf` in the root | | | `terraform fmt -check -recursive` (`validate` needs `init`, which downloads providers) | Discovery tested |
| Helm | `Chart.yaml` | | | `helm lint .` | Discovery tested |

Framework detection covers, among others: React, Next.js, Vue, Nuxt, Angular, Svelte, Express,
NestJS, Django, Flask, FastAPI, Spring Boot, Ktor, Android, ASP.NET Core, Laravel, Symfony, Rails,
Gin, Echo, Actix Web, Axum, Vapor, Flutter, CMake, Docker and Docker Compose.

"Discovery tested" means unit tests in `tests/test_ecosystems.py` build a minimal project with the
real manifest conventions and check the exact command Forge plans. It does **not** mean Forge's CI
has run that toolchain. Test-count parsing exists for pytest, unittest, Jest summaries,
Go (`go test -v` and summary lines), cargo, TAP and JUnit XML; for other runners the exit code is
recorded and counts are `INCONCLUSIVE` when a passing run prints no recognisable summary.

Missing an ecosystem or a convention? Command discovery lives in
[`src/forge/inspect/commands.py`](../src/forge/inspect/commands.py) and is a good first
contribution: add the rule and a case in `tests/test_ecosystems.py`.
