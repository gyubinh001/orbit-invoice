"""Shared fakes: just enough of a Horizon client to exercise the app offline.

The fakes mirror the *shape* of the stellar-sdk call chain the app uses, so a
change in the app's network access shows up as a test failure instead of a
silent behaviour change.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest
from stellar_sdk import Keypair

from orbit.config import Settings


def account(byte: int) -> str:
    """A deterministic, checksum-valid Stellar account id for fixtures."""

    return Keypair.from_raw_ed25519_public_key(bytes([byte]) * 32).public_key


def _settings(home: Path) -> Settings:
    return Settings(
        network="testnet",
        horizon_url="https://horizon-testnet.stellar.org",
        network_passphrase="Test SDF Network ; September 2015",
        friendbot_url="https://friendbot.stellar.org",
        explorer_url="https://stellar.expert/explorer/testnet",
        home=home,
    )


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    resolved = _settings(tmp_path / ".orbit")
    resolved.ensure_dirs()
    return resolved


class _Callable:
    def __init__(self, payload):
        self._payload = payload

    def call(self):
        return self._payload


class FakeServer:
    """A scripted Horizon server."""

    def __init__(self, *, paths=None, payments=None, transactions=None, tx_payments=None):
        self.paths = paths or []
        self._payments = payments or []
        self._transactions = transactions or {}
        self._tx_payments = tx_payments or {}

    # -- path finding ------------------------------------------------------
    def strict_receive_paths(self, source_asset, destination_asset, destination_amount):
        return _Callable({"_embedded": {"records": self.paths}})

    # -- payments ----------------------------------------------------------
    def payments(self):
        return self

    def for_account(self, account):
        return self

    def for_transaction(self, tx_hash):
        self._current_tx = tx_hash
        return self

    def order(self, **kwargs):
        return self

    def limit(self, value):
        return self

    def call(self):
        if getattr(self, "_current_tx", None):
            records = self._tx_payments.get(self._current_tx, [])
            self._current_tx = None
            return {"_embedded": {"records": records}}
        return {"_embedded": {"records": self._payments}}

    # -- transactions ------------------------------------------------------
    def transactions(self):
        return self

    def transaction(self, tx_hash):
        return _Callable(self._transactions[tx_hash])


def payment_record(
    *,
    to: str,
    to_muxed_id: int,
    amount: str,
    asset: str = "TUSDC:GISS",
    tx_hash: str = "deadbeef",
    ledger: int = 1234,
    sender: str = "GCLIENT",
    successful: bool = True,
    record_type: str = "path_payment_strict_send",
) -> dict:
    record = {
        "type": record_type,
        "to": to,
        "to_muxed_id": str(to_muxed_id),
        "amount": amount,
        "transaction_hash": tx_hash,
        "ledger": ledger,
        "from": sender,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "transaction_successful": successful,
    }
    code, _, issuer = asset.partition(":")
    if asset == "XLM":
        record["asset_type"] = "native"
    else:
        record["asset_type"] = "credit_alphanum4"
        record["asset_code"] = code
        record["asset_issuer"] = issuer
    return record


def transaction_record(tx_hash: str, *, ledger: int = 1234, memo: str | None = None, successful: bool = True) -> dict:
    return {
        "hash": tx_hash,
        "ledger": ledger,
        "successful": successful,
        "memo": memo,
        "memo_type": "text" if memo else "none",
    }
