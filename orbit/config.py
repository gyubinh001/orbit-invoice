"""Network and local-storage configuration.

Everything the rest of the package needs to know about *where* it runs lives
here: which Stellar network, which Horizon endpoint, and which directory holds
the merchant's keys, invoices and receipts.

Configuration is intentionally environment-first so a judge can clone the repo,
run ``pip install -r requirements.txt`` and go::

    ORBIT_NOME        # not used; kept here so typos are obvious
    ORBIT_NETWORK     # "testnet" (default) or "mainnet"
    ORBIT_HOME        # state directory (default: ./.orbit)
    ORBIT_MERCHANT    # optional secret seed of the merchant account
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

#: Supported networks.  ``passphrase`` is the network id that gets signed into
#: every transaction; using the wrong one produces a valid signature on the
#: wrong chain, so it is kept next to the endpoint instead of being retyped.
NETWORKS: dict[str, dict[str, str | None]] = {
    "testnet": {
        "horizon": "https://horizon-testnet.stellar.org",
        "passphrase": "Test SDF Network ; September 2015",
        "friendbot": "https://friendbot.stellar.org",
        "explorer": "https://stellar.expert/explorer/testnet",
    },
    "mainnet": {
        "horizon": "https://horizon.stellar.org",
        "passphrase": "Public Global Stellar Network ; September 2015",
        "friendbot": None,
        "explorer": "https://stellar.expert/explorer/public",
    },
}

DEFAULT_NETWORK = "testnet"
DEFAULT_HOME = ".orbit"


@dataclass(frozen=True)
class Settings:
    """Resolved runtime settings."""

    network: str
    horizon_url: str
    network_passphrase: str
    friendbot_url: str | None
    explorer_url: str
    home: Path

    # -- derived paths -----------------------------------------------------
    @property
    def keys_dir(self) -> Path:
        return self.home / "keys"

    @property
    def invoices_path(self) -> Path:
        return self.home / "invoices.json"

    @property
    def receipts_dir(self) -> Path:
        return self.home / "receipts"

    @property
    def exports_dir(self) -> Path:
        return self.home / "exports"

    def ensure_dirs(self) -> None:
        for path in (self.home, self.keys_dir, self.receipts_dir, self.exports_dir):
            path.mkdir(parents=True, exist_ok=True)
        # Keys are secrets: keep the directory owner-only.
        try:
            self.keys_dir.chmod(0o700)
        except OSError:  # pragma: no cover - non-POSIX filesystems
            pass

    def explorer_tx(self, tx_hash: str) -> str:
        return f"{self.explorer_url}/tx/{tx_hash}"

    def explorer_account(self, account: str) -> str:
        return f"{self.explorer_url}/account/{account}"


def load_settings(
    network: str | None = None,
    home: str | Path | None = None,
) -> Settings:
    """Build :class:`Settings` from arguments, then environment, then defaults."""

    resolved_network = (network or os.environ.get("ORBIT_NETWORK") or DEFAULT_NETWORK).lower()
    if resolved_network not in NETWORKS:
        raise ValueError(
            f"unknown network {resolved_network!r}; expected one of {sorted(NETWORKS)}"
        )

    resolved_home = Path(home or os.environ.get("ORBIT_HOME") or DEFAULT_HOME).expanduser()

    spec = NETWORKS[resolved_network]
    settings = Settings(
        network=resolved_network,
        horizon_url=str(os.environ.get("ORBIT_HORIZON") or spec["horizon"]),
        network_passphrase=str(spec["passphrase"]),
        friendbot_url=(os.environ.get("ORBIT_FRIENDBOT") or spec["friendbot"]),  # type: ignore[arg-type]
        explorer_url=str(spec["explorer"]),
        home=resolved_home,
    )
    return settings
