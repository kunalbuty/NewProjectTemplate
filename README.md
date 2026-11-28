# Project Starter

A WSL/Linux starter with two Vite + React + TypeScript frontends, one FastAPI backend, and raw MySQL DAOs. Users and admins have separate tables, sessions, and login pages.

## First-time setup

Use WSL with Linux Python 3.12+ (including venv), Linux Node.js 22.12+ and npm, and a running MySQL 8.4 server. `.nvmrc` selects Node 24. Keep the checkout under `~/projects` for faster installs and file watching. Do not reuse Windows virtual environments or node_modules.

```bash
# If using nvm:
nvm install
nvm use
bash scripts/setup.sh
```

Setup installs Python and both frontends' dependencies, then prompts for:

- Project display name and slug, database name, and application MySQL username.
- Optional new Git repository URL (HTTPS or SSH). Setup switches `origin` for fetching and pushing, preserving files and commit history. Create the destination repository with your Git host first; setup does not create it or push commits. Enter skips this step. The choice is remembered on reruns; remove `REPOSITORY_CONFIGURED` from `.env` to prompt again.
- MySQL host/port and development ports (available defaults are offered).
- MySQL administrator credentials used only to create the database and account.

On a fresh database, setup creates the application administrator with username **admin** and password **admin**. This is separate from the MySQL administrator. Existing active admin accounts are preserved, and an existing `admin` account is never reset or re-enabled.

It generates the application database password, saves project settings and application credentials to the root `.env` with mode 600, applies migrations, updates frontend package names/titles and branding, and offers to start everything. Administrator database credentials are not saved. The application MySQL account receives privileges only on its project schema, including the DDL privileges needed by migrations.

Use `bash scripts/setup.sh --no-start` to omit the startup prompt. Reruns preserve saved names, ports, credentials, and existing admin passwords. Existing database/account collisions are rejected rather than overwritten. MySQL DDL is not transactional: inspect partial database/account creation before retrying after a provisioning failure.

The script checks system prerequisites; it does not install OS packages or change your MySQL server configuration. Override Python with `PYTHON=python3.13 bash scripts/setup.sh`. On Ubuntu, install the matching python3.x-venv package if needed.

For the optional Docker database, export `MYSQL_ROOT_PASSWORD` in your terminal, then run `docker compose up -d --wait db` before setup. Select MySQL port **3307** in the wizard. Keep that password available for subsequent Compose commands; it is not written to the project env file. The container publishes only on loopback. For multiple database containers, also export distinct `MYSQL_COMPOSE_PROJECT` and `MYSQL_PORT` values.

## Start, stop, and status

Run these from the project root in WSL:

```bash
bash scripts/start-all.sh
bash scripts/status.sh
bash scripts/stop-all.sh
```

Individual scripts are `start-backend.sh`, `stop-backend.sh`, `start-frontend.sh`, `stop-frontend.sh`, `start-admin.sh`, and `stop-admin.sh`, all under `scripts/`.

Processes run in the background with reload enabled. The manager checks readiness, avoids duplicate starts, validates recorded process identities before stopping them, and rolls back newly started services if start-all fails. Runtime state is private to the checkout in `.run/`. Stop-all stops the three application services; MySQL stays running. Use `docker compose stop db` separately for the optional database.

Default addresses:

| Component | Address |
| --- | --- |
| Main frontend | http://localhost:5173 |
| Admin frontend | http://localhost:5174 |
| Shared API docs | http://127.0.0.1:8000/docs |

Both frontends proxy `/api` to the shared backend. Use `localhost` consistently in the browser. The admin dashboard creates, lists, enables, and disables users. Regular users can also choose **Sign up** on the main login page; signup creates their account and signs them into the placeholder page. Public signup cannot create administrators.

## Configuration

Backend code uses the same accessor style as TraderSim:

```python
from app.config import Config

config = Config()
host = config.get("DB_HOST")
port = config.get_int("DB_PORT")
secure = config.get_bool("COOKIE_SECURE")
```

Values resolve in this order: defaults, root `.env`, process environment, explicit `Config(values={...})` overrides. `get_config()` returns a cached instance. Restart processes after changing configuration. Ports, booleans, pool size, session duration, and logging settings are validated.

Setup records the absolute checkout directory in `PROJECT_ROOT` (for example `/home/you/projects/my-project`) and refreshes it on reruns. Read it with `config.get("PROJECT_ROOT")`. This is the project root, regardless of the directory from which setup was invoked.

Root `.env` contains project, database, ports, origins, cookie, and logging settings. `Admin/.env` contains frontend branding/navigation. Vite uses `import.meta.env.VITE_*`; never place secrets in `VITE_` variables. `.env.example` documents the defaults.

## Logging

The root `logs/` directory is created automatically at runtime and ignored by Git. Logs rotate at 5 MiB with five backups by default.

| File | Contents |
| --- | --- |
| application.log | API lifecycle and unexpected errors |
| requests.log | Request method, route template, status, duration, request ID |
| auth.log | Authentication events without passwords or session tokens |
| database.log | Connection pool and transaction events without SQL parameters |
| backend.log, frontend.log, admin.log | Managed process output |

```python
from app.logger import Logger

logger = Logger("Example", "application.log")
logger.Info("Operation completed")
logger.Debug("Diagnostic detail")
# Inside an exception handler:
# logger.Exception("Operation failed")
```

`Warning`, `Error`, and `get_logger()` are also available. Application logs include UTC timestamps, source location, and request correlation IDs, also returned in `X-Request-ID`. Request logs omit query strings, request bodies, and cookies. The configured database password is redacted from application log formatting; keep other secrets out of custom log messages.

Configure `LOG_LEVEL`, `LOG_CONSOLE_LEVEL`, `LOG_MAX_BYTES`, and `LOG_BACKUP_COUNT` in `.env`. `LOG_DIR` relocates application logs; process output remains under root `logs/`.

```bash
tail -f logs/application.log logs/requests.log
```

## Structure and database changes

- `Backend/app/`: routes, services, schemas, per-table DAOs, configuration, logging, and shared database connector.
- `Backend/sql/migrations/`: numbered SQL migrations.
- `Backend/scripts/`: provisioning, migration, account creation, and project setup.
- `Backend/tests/`: unit and MySQL integration tests.
- `Frontend/` and `Admin/Frontend/`: separate Vite applications.
- `scripts/`: WSL setup and process control.

From `Backend`:

```bash
.venv/bin/python -m scripts.setup_db                 # Migrate and prune expired sessions
.venv/bin/python -m scripts.setup_db --seed          # Create a regular user
.venv/bin/python -m scripts.setup_db --seed-admin    # Create an admin
```

Optional `--email` and `--name` arguments prefill account details. Noninteractive account creation can use `SEED_PASSWORD` or `SEED_ADMIN_PASSWORD` environment variables.

`COMPLEX_PASSWORD=false` is the default and allows passwords of 1–128 characters. Set it to `true` to require at least 12 characters with uppercase, lowercase, a number, and a symbol for signup, admin-created users, and CLI account creation. It does not invalidate existing passwords. The explicit bootstrap `admin` / `admin` account is exempt from this policy.

Migrations run under an advisory lock and record checksums. Add a new numbered migration instead of editing an applied one. Inspect partial changes after failed DDL. The runner supports ordinary SQL, not client-side DELIMITER directives.

Keep parameterized SQL in DAOs. Use `db.transaction()` and pass its connector to participating DAOs for atomic operations. User routes require `get_current_user`; admin routes require `get_current_admin`. Passwords use Argon2; only hashes of session tokens are stored. User/admin sessions and cookies are separate, and mutations check the appropriate configured origin. Signup is public; email verification and password recovery are not included.

## Checks and reuse

```bash
(cd Backend && .venv/bin/python -m pytest)
Backend/.venv/bin/python -m ruff check --config Backend/pyproject.toml Backend scripts/manage.py
npm --prefix Frontend run lint
npm --prefix Frontend run build
npm --prefix Admin/Frontend run lint
npm --prefix Admin/Frontend run build
```

Integration tests require `RUN_MYSQL_TESTS=1` and DB variables pointing to a dedicated database ending in `_test`. CI runs these tests and frontend checks. Health endpoints are `/api/health/live` and `/api/health/ready` (includes database connectivity).

Keep lockfiles and constraints. To create another project, copy source without `.env` files, `.venv`, node_modules, dist, caches, logs, `.run`, or database volumes, then run setup. LF line endings are enforced by `.gitattributes`.

## Deployment

Serve both frontends with SPA fallback and same-origin `/api` reverse proxies. Configure exact HTTPS origins and `COOKIE_SECURE=true`. Use runtime database credentials with narrower privileges than migration credentials, backups, and reverse-proxy rate limits before public deployment. Development process scripts are intended for WSL/local development.
