"""Account keys.

Three roles exist in a demonstration run:

``issuer``    issues the demo asset (only used by ``orbit demo``)
``merchant``  receives invoice payments; one account, many invoices
``client``    pays an invoice (only used by ``orbit demo``)

Secrets are written to ``<home>/keys/<role>.secret`` with mode 0600 and never
printed by the CLI.  The merchant secret can also be supplied as
``ORBIT_MERCHANT`` so CI or a hosted deployment keeps it out of the filesystem.
"""

from __future__ import annotations

import os
from pathlib import Path

from stellar_sdk import Keypair

from .config import Settings

ROLES = ("merchant", "issuer", "client")

ENV_SECRETS = {
    "merchant": "ORBIT_MERCHANT",
    "issuer": "ORBIT_ISSUER",
    "client": "ORBIT_CLIENT",
}


class MissingKeyError(RuntimeError):
    """Raised when a role has no key yet and the caller asked for one."""


def secret_path(settings: Settings, role: str) -> Path:
    return settings.keys_dir / f"{role}.secret"


def _read_secret(settings: Settings, role: str) -> str | None:
    env_name = ENV_SECRETS.get(role)
    if env_name and os.environ.get(env_name):
        return os.environ[env_name].strip()
    path = secret_path(settings, role)
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return None


def load(settings: Settings, role: str) -> Keypair:
    """Load an existing keypair for ``role``."""

    if role not in ROLES:
        raise ValueError(f"unknown role {role!r}; expected one of {ROLES}")
    secret = _read_secret(settings, role)
    if not secret:
        raise MissingKeyError(
            f"no {role} key yet — run `orbit init --role {role}` first"
        )
    return Keypair.from_secret(secret)


def load_or_create(settings: Settings, role: str) -> Keypair:
    """Load the keypair for ``role``, creating and persisting one if needed."""

    try:
        return load(settings, role)
    except MissingKeyError:
        keypair = Keypair.random()
        save(settings, role, keypair)
        return keypair


def save(settings: Settings, role: str, keypair: Keypair) -> Path:
    path = secret_path(settings, role)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.parent.chmod(0o700)
    except OSError:  # pragma: no cover
        pass
    # Write via a temporary file so a crash cannot leave a half-written seed.
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(keypair.secret, encoding="utf-8")
    try:
        tmp.chmod(0o600)
    except OSError:  # pragma: no cover
        pass
    os.replace(tmp, path)
    return path


def public_key(settings: Settings, role: str) -> str:
    return load(settings, role).public_key
