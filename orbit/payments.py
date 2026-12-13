"""Network operations: funding, trustlines, payments, path payments, offers.

Every function that touches the chain returns the Horizon response from
``submit_transaction`` (hash, ledger, successful, ...) so callers can record
real evidence instead of inferring success from the absence of an exception.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import requests
from stellar_sdk import Account, Asset, Keypair, Server, TransactionBuilder
from stellar_sdk.exceptions import NotFoundError

from .assets import parse_asset, quantize_amount
from .config import Settings

DEFAULT_TIMEOUT = 60


class NetworkError(RuntimeError):
    """Raised when the network rejects something the caller asked for."""


@dataclass
class Submitted:
    hash: str
    ledger: int
    successful: bool
    raw: dict

    @classmethod
    def from_response(cls, response: dict) -> "Submitted":
        return cls(
            hash=response["hash"],
            ledger=int(response.get("ledger", 0)),
            successful=bool(response.get("successful", True)),
            raw=response,
        )


def server_for(settings: Settings) -> Server:
    return Server(horizon_url=settings.horizon_url)


def account_exists(server: Server, account_id: str) -> bool:
    try:
        server.load_account(account_id)
        return True
    except NotFoundError:
        return False


def fund_with_friendbot(settings: Settings, public_key: str) -> dict:
    """Create a testnet account through Friendbot. Mainnet has no Friendbot."""

    if not settings.friendbot_url:
        raise NetworkError(f"{settings.network} has no Friendbot; fund {public_key} manually")
    response = requests.get(settings.friendbot_url, params={"addr": public_key}, timeout=DEFAULT_TIMEOUT)
    if response.status_code != 200:
        raise NetworkError(f"friendbot failed for {public_key}: {response.status_code} {response.text[:200]}")
    return response.json()


def ensure_funded(server: Server, settings: Settings, keypair: Keypair) -> bool:
    """Fund ``keypair`` on testnet if it has no account yet. Returns True if funded."""

    if account_exists(server, keypair.public_key):
        return False
    fund_with_friendbot(settings, keypair.public_key)
    # Friendbot returns after the transaction is submitted; the account is
    # immediately usable, but a second read makes the failure mode obvious.
    if not account_exists(server, keypair.public_key):  # pragma: no cover - race
        raise NetworkError(f"friendbot reported success but {keypair.public_key} is still missing")
    return True


def builder_for(server: Server, settings: Settings, keypair: Keypair, base_fee: int | None = None) -> TransactionBuilder:
    account: Account = server.load_account(keypair.public_key)
    fee = base_fee if base_fee is not None else server.fetch_base_fee()
    return TransactionBuilder(
        source_account=account,
        network_passphrase=settings.network_passphrase,
        base_fee=fee,
    )


def submit(server: Server, builder: TransactionBuilder, signers: list[Keypair]) -> Submitted:
    envelope = builder.set_timeout(DEFAULT_TIMEOUT).build()
    for signer in signers:
        envelope.sign(signer)
    response = server.submit_transaction(envelope)
    if not response.get("successful", True):  # pragma: no cover - Horizon errors raise
        raise NetworkError(f"transaction {response.get('hash')} failed: {response}")
    return Submitted.from_response(response)


# --------------------------------------------------------------------------
# Operations used by the demo and by the client-side payer
# --------------------------------------------------------------------------
def ensure_trustline(server: Server, settings: Settings, keypair: Keypair, asset: Asset, limit: str | None = None) -> Submitted | None:
    """Add a trustline unless it already exists. Returns None when it existed."""

    account = server.load_account(keypair.public_key)
    balances = (account.raw_data or {}).get("balances", [])
    if any(
        balance.get("asset_code") == asset.code and balance.get("asset_issuer") == asset.issuer
        for balance in balances
    ):
        return None
    builder = builder_for(server, settings, keypair).append_change_trust_op(asset=asset, limit=limit)
    return submit(server, builder, [keypair])


def send_payment(
    server: Server,
    settings: Settings,
    source: Keypair,
    destination: str,
    asset: str,
    amount: str | Decimal,
    memo: str | None = None,
) -> Submitted:
    """A plain payment (the invoice asset is what the payer holds)."""

    from stellar_sdk import Memo  # local import keeps the module import cheap

    builder = builder_for(server, settings, source).append_payment_op(
        destination=destination,
        asset=parse_asset(asset),
        amount=str(quantize_amount(amount)),
    )
    if memo:
        builder.add_text_memo(memo[:28])
    return submit(server, builder, [source])


def path_payment(
    server: Server,
    settings: Settings,
    source: Keypair,
    destination: str,
    send_asset: str,
    send_max: str | Decimal,
    destination_asset: str,
    destination_amount: str | Decimal,
    path: list[str] | None = None,
    memo: str | None = None,
) -> Submitted:
    """Strict-send path payment: spend at most ``send_max``, deliver exactly the amount."""

    builder = builder_for(server, settings, source).append_path_payment_strict_send_op(
        destination=destination,
        send_asset=parse_asset(send_asset),
        send_amount=str(quantize_amount(send_max)),
        dest_asset=parse_asset(destination_asset),
        dest_min=str(quantize_amount(destination_amount)),
        path=[parse_asset(hop) for hop in (path or [])],
    )
    if memo:
        builder.add_text_memo(memo[:28])
    return submit(server, builder, [source])


def path_payment_exact_delivery(
    server: Server,
    settings: Settings,
    source: Keypair,
    destination: str,
    send_asset: str,
    send_max: str | Decimal,
    destination_asset: str,
    destination_amount: str | Decimal,
    path: list[str] | None = None,
    memo: str | None = None,
) -> Submitted:
    """Strict-receive path payment: deliver exactly the invoice amount, spending at most ``send_max``.

    Invoicing wants this direction rather than strict-send: the amount that must
    arrive is fixed, and any price improvement simply costs the payer less.
    """

    builder = builder_for(server, settings, source).append_path_payment_strict_receive_op(
        destination=destination,
        send_asset=parse_asset(send_asset),
        send_max=str(quantize_amount(send_max)),
        dest_asset=parse_asset(destination_asset),
        dest_amount=str(quantize_amount(destination_amount)),
        path=[parse_asset(hop) for hop in (path or [])],
    )
    if memo:
        builder.add_text_memo(memo[:28])
    return submit(server, builder, [source])


def issue_asset(
    server: Server,
    settings: Settings,
    issuer: Keypair,
    destination: str,
    asset: str,
    amount: str | Decimal,
) -> Submitted:
    """Demo helper: move an issued asset from the issuer to a holder."""

    builder = builder_for(server, settings, issuer).append_payment_op(
        destination=destination,
        asset=parse_asset(asset),
        amount=str(quantize_amount(amount)),
    )
    return submit(server, builder, [issuer])


def create_sell_offer(
    server: Server,
    settings: Settings,
    keypair: Keypair,
    selling: str,
    buying: str,
    amount: str | Decimal,
    price: str | Decimal,
) -> Submitted:
    """Post liquidity so path payments have something to trade against."""

    builder = builder_for(server, settings, keypair).append_manage_sell_offer_op(
        selling=parse_asset(selling),
        buying=parse_asset(buying),
        amount=str(quantize_amount(amount)),
        price=str(price),
    )
    return submit(server, builder, [keypair])
