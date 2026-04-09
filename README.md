# op-env

1Password-backed secrets management for development workflows. Shell CLI + Python SDK.

Secrets live in 1Password. Your `.env.tpl` declares what you need. `op-env` resolves them.

## How It Works

```
.env.tpl (committed)          .env (gitignored, mode 600)
┌─────────────────────┐       ┌─────────────────────┐
│ API_KEY=op://V/I/f  │──────>│ API_KEY=sk-abc123   │
│ DB_HOST=localhost    │  op   │ DB_HOST=localhost    │
└─────────────────────┘ inject └─────────────────────┘
```

- **Secret references** (`op://Vault/Item/field`) are resolved via 1Password
- **Plain values** are passed through as-is
- The generated `.env` is gitignored and written with mode `0600`
- Writes are atomic (temp file + move) — no partial `.env` on failure

## Install

```bash
git clone https://github.com/Calq-dev/op-env.git ~/.op-env
~/.op-env/install.sh
```

This symlinks `op-env` into your PATH. Optionally installs the Python package too.

## CLI Usage

### Set up a new project

```bash
cd ~/Projects/my-app
op-env init
# Creates .env.tpl and adds .env to .gitignore
```

Edit `.env.tpl` with your secret references:

```
DATABASE_PASSWORD=op://Development/My Database/password
API_KEY=op://Development/My API/api key
DATABASE_HOST=localhost
```

### Resolve secrets (once per session)

```bash
op-env write
# Resolves op:// references → .env (mode 600) via 1Password
```

### Run commands with secrets

```bash
op-env run docker compose up -d
op-env run python manage.py migrate
op-env run ./scripts/deploy.sh
```

Loads `.env` if it exists, falls back to `op run` (requires 1Password auth) if not.

Note: `run` works with external commands only, not shell builtins. For shell commands use `op-env run bash -c "..."`.

### Validate your template

```bash
op-env check
# Validates op:// format, detects missing =, checks .env freshness and permissions
```

### Clean up

```bash
op-env clean
# Removes the generated .env file
```

## Python SDK

For programmatic secret resolution in Python applications.

```bash
pip install op-env              # CLI fallback only
pip install op-env[sdk]         # with 1Password Python SDK (recommended)
```

### Resolve a single secret

```python
import asyncio
from op_env import resolve

secret = asyncio.run(resolve("op://Vault/Item/field"))
```

### Load all secrets from .env.tpl

```python
import asyncio
from op_env import load

# Returns dict of resolved secrets
secrets = asyncio.run(load())

# Or load into os.environ directly
asyncio.run(load(into_env=True))

# Explicit path
secrets = asyncio.run(load("/path/to/.env.tpl"))
```

### Resolution order

1. **1Password SDK** — if `onepassword-sdk` is installed and `OP_SERVICE_ACCOUNT_TOKEN` is set. Authenticates once and resolves all secrets in a single session.
2. **`op` CLI** — falls back to `op read` per reference. Note: the `op://` reference path is visible in the process list.

The SDK path is faster (no subprocess per secret, single auth) and works headlessly in CI.

## Security

- `.env` is written with mode `0600` (owner read/write only)
- Writes are atomic: secrets go to a temp file first, then `mv` into place
- `.env` loading in `op-env run` parses key=value pairs without shell evaluation (no command injection via crafted `.env` values)
- The CLI fallback (`op read`) exposes the `op://` reference path (vault/item/field) in the process list — use the Python SDK with a service account for sensitive environments
- Service accounts follow the principle of least privilege — grant access only to the vaults needed

## Project Layout

```
op-env/
├── bin/op-env              # Shell CLI (init, write, run, check, clean)
├── src/op_env/__init__.py  # Python SDK (resolve, load, parse_tpl, find_tpl)
├── template/
│   └── .env.tpl.example    # Example template
├── install.sh              # One-time install script
├── pyproject.toml          # Python package config (pip installable)
└── LICENSE                 # MIT
```

## Requirements

- [1Password CLI](https://developer.1password.com/docs/cli/) (`op`) installed and signed in
- For Python SDK mode: `OP_SERVICE_ACCOUNT_TOKEN` env var + `pip install op-env[sdk]`
- Python >= 3.9 (for the Python SDK)

## License

MIT
