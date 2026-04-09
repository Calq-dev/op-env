"""
op-env Python SDK — resolve 1Password secrets at runtime.

Supports two modes:
1. Service Account (recommended for CI and programmatic use):
   Resolves secrets via the 1Password Python SDK. Requires OP_SERVICE_ACCOUNT_TOKEN.

2. CLI fallback (for local development):
   Shells out to `op read` when the SDK is unavailable or no service account is set.
   Note: the op:// reference path is visible in the process list when using the CLI fallback.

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

__version__ = "0.2.0"


def find_tpl(start: Path | str | None = None) -> Path:
    """Walk up from start (default: cwd) to find .env.tpl."""
    current = Path(start) if start else Path.cwd()
    current = current.resolve()
    while True:
        candidate = current / ".env.tpl"
        if candidate.is_file():
            return candidate
        parent = current.parent
        if parent == current:
            raise FileNotFoundError(
                f"No .env.tpl found (searched up from {start or Path.cwd()})"
            )
        current = parent


def parse_tpl(path: Path | str | None = None) -> dict[str, str]:
    """Parse .env.tpl into {key: value} pairs, skipping comments and blanks."""
    tpl = Path(path) if path else find_tpl()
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


async def _get_client() -> object:
    """Authenticate with 1Password SDK. Returns a Client or raises."""
    from onepassword import Client  # type: ignore[import-untyped]

    token = os.environ.get("OP_SERVICE_ACCOUNT_TOKEN", "")
    return await Client.authenticate(
        auth=token,
        integration_name="op-env",
        integration_version=__version__,
    )


async def resolve(reference: str) -> str:
    """Resolve a single op:// reference to its secret value.

    Uses the 1Password Python SDK if available and OP_SERVICE_ACCOUNT_TOKEN is set.
    Falls back to `op read` CLI command otherwise.

    Note: the CLI fallback exposes the op:// reference path in the process list.
    For sensitive environments, install onepassword-sdk and use a service account.
    """
    if not reference.startswith("op://"):
        return reference  # plain value, pass through

    # Try SDK first (requires service account token)
    if os.environ.get("OP_SERVICE_ACCOUNT_TOKEN"):
        try:
            client = await _get_client()
            return await client.secrets.resolve(reference)  # type: ignore[union-attr]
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

    Authenticates once with 1Password and resolves all secrets in a single session.
    Falls back to per-secret CLI calls if the SDK is unavailable.

    Args:
        path: Path to .env.tpl. If None, searches upward from cwd.
        into_env: If True, also set resolved values in os.environ.

    Returns:
        Dict of resolved {key: value} pairs.
    """
    tpl_path = Path(path) if path else None
    entries = parse_tpl(tpl_path)

    # Separate op:// references from plain values
    secrets = {k: v for k, v in entries.items() if v.startswith("op://")}
    plain = {k: v for k, v in entries.items() if not v.startswith("op://")}

    resolved: dict[str, str] = dict(plain)

    if secrets:
        # Try SDK batch resolution (one auth, N resolves)
        client = None
        if os.environ.get("OP_SERVICE_ACCOUNT_TOKEN"):
            try:
                client = await _get_client()
            except ImportError:
                pass

        for key, ref in secrets.items():
            if client:
                resolved[key] = await client.secrets.resolve(ref)  # type: ignore[union-attr]
            else:
                # CLI fallback: one subprocess per secret
                result = subprocess.run(
                    ["op", "read", ref],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                resolved[key] = result.stdout.strip()

    if into_env:
        os.environ.update(resolved)

    return resolved
