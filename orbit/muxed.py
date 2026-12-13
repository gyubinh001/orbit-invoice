"""Muxed accounts (SEP-23): one Stellar account, many invoice addresses.

A muxed account packs a 64-bit id into the address itself, so ``M...`` is a
Stellar address that resolves to a normal ``G...`` account plus an id.  Payments
to it land in the same account, but Horizon reports ``to_muxed_id`` on the
payment — which means a merchant needs exactly **one** account for unlimited
invoices and never has to trust a memo for reconciliation.  Memos are still
attached for humans and explorers; the id is what the app matches on.
"""

from __future__ import annotations

import secrets

from stellar_sdk import MuxedAccount, StrKey

MAX_MUXED_ID = 2**64 - 1


class MuxedAddressError(ValueError):
    """Raised when an address cannot be decoded as a muxed account."""


def new_muxed_id(exclude: set[int] | None = None, rng: secrets.SystemRandom | None = None) -> int:
    """A random invoice id, avoiding ids already in use."""

    exclude = exclude or set()
    random = rng or secrets.SystemRandom()
    for _ in range(1000):
        candidate = random.randrange(1, 2**63)
        if candidate not in exclude:
            return candidate
    raise RuntimeError("could not allocate a free muxed id")  # pragma: no cover


def to_muxed(account_id: str, muxed_id: int) -> str:
    """``G...`` + id -> ``M...``."""

    if not (1 <= muxed_id <= MAX_MUXED_ID):
        raise MuxedAddressError("muxed id must be between 1 and 2^64-1")
    return MuxedAccount(account_id, muxed_id).account_muxed


def to_account_id(address: str) -> str:
    """``M...`` (or ``G...``) -> the underlying ``G...`` account."""

    text = (address or "").strip()
    if StrKey.is_valid_ed25519_public_key(text):
        return text
    try:
        return MuxedAccount.from_account(text).account_id
    except Exception as exc:  # noqa: BLE001 - any decode failure means "not an address"
        raise MuxedAddressError(f"{address!r} is not a muxed or Stellar account address") from exc


def muxed_id_of(address: str) -> int | None:
    """The id packed into an ``M...`` address, or ``None`` for a plain ``G...``."""

    text = (address or "").strip()
    if StrKey.is_valid_ed25519_public_key(text):
        return None
    try:
        return int(str(MuxedAccount.from_account(text).account_muxed_id))
    except Exception as exc:  # noqa: BLE001
        raise MuxedAddressError(f"{address!r} is not a muxed account address") from exc
