"""
op-env Python SDK — resolve 1Password secrets at runtime.

Supports two modes:
1. Service Account (recommended for CI and programmatic use):
   Resolves secrets via the 1Password Python SDK. Requires OP_SERVICE_ACCOUNT_TOKEN.

2. CLI fallback (for local development):
   Shells out to `op inject` when the SDK is unavailable or no service account is set.

Usage:
    import asyncio
    from op_env import resolve, load

    # Resolve a single reference
    secret = asyncio.run(resolve("op://Vault/Item/field"))

    # Load all secrets from .env.tpl
    secrets = asyncio.run(load())  # returns dict[str, str]
    secrets = asyncio.run(load("/path/to/.env.tpl"))

    # Load into os.environ
    asyncio.run(load(into_env=True))
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

__all__ = ["resolve", "load", "parse_tpl", "find_tpl"]


def find_tpl(start: Path | None = None) -> Path:
    """Walk up from start (default: cwd) to find .env.tpl."""
    current = start or Path.cwd()
    while True:
        candidate = current / ".env.tpl"
        if candidate.is_file():
            return candidate
        parent = current.parent
        if parent == current:
            raise FileNotFoundError("No .env.tpl found (searched up from {})".format(start or Path.cwd()))
        current = parent


def parse_tpl(path: Path | None = None) -> dict[str, str]:
    """Parse .env.tpl into {key: value} pairs, skipping comments and blanks."""
    tpl = path or find_tpl()
    entries: dict[str, str] = {}
    for line in tpl.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        entries[key.strip()] = value.strip()
    return entries


async def resolve(reference: str) -> str:
    """Resolve a single op:// reference to its secret value.

    Uses the 1Password Python SDK if available and OP_SERVICE_ACCOUNT_TOKEN is set.
    Falls back to `op read` CLI command otherwise.
    """
    if not reference.startswith("op://"):
        return reference  # plain value, pass through

    # Try SDK first (requires service account token)
    token = os.environ.get("OP_SERVICE_ACCOUNT_TOKEN")
    if token:
        try:
            from onepassword import Client  # type: ignore[import-untyped]

            client = await Client.authenticate(
                auth=token,
                integration_name="op-env",
                integration_version="0.1.0",
            )
            return await client.secrets.resolve(reference)
        except ImportError:
            pass  # SDK not installed, fall through to CLI

    # Fallback: op CLI
    result = subprocess.run(
        ["op", "read", reference],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


async def load(
    path: Path | str | None = None,
    *,
    into_env: bool = False,
) -> dict[str, str]:
    """Load and resolve all secrets from .env.tpl.

    Args:
        path: Path to .env.tpl. If None, searches upward from cwd.
        into_env: If True, also set resolved values in os.environ.

    Returns:
        Dict of resolved {key: value} pairs.
    """
    tpl_path = Path(path) if path else None
    entries = parse_tpl(tpl_path)

    resolved: dict[str, str] = {}
    for key, value in entries.items():
        resolved[key] = await resolve(value)

    if into_env:
        os.environ.update(resolved)

    return resolved
