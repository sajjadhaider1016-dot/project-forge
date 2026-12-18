# Configuration and environment variables

Find required configuration **names**:
- Python: `os.environ[...]`, `os.getenv(...)`, pydantic `BaseSettings` fields, Django `settings.py`.
- Node: `process.env.X`, `import.meta.env.X`, dotenv usage, config packages.
- Go: `os.Getenv`, `envconfig` struct tags. Java: `@Value("${...}")`, `application.yml`.
- Containers: `ENV`, `ARG`, compose `environment:`/`env_file:`; Kubernetes `env:`/`envFrom:`.
- Templates: `.env.example`, `.env.sample`.

Report a table: name, where read (file:line), required/optional (default present?), documented in template?, set in target (as confirmed by the user).

Never: read `.env`/secret stores to get values, print values, commit generated `.env` files, or copy production values into local configs.
