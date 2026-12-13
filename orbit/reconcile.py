"""Reconciliation: turn on-chain payments into invoice status.

The merchant account receives every invoice payment, so the app walks its
payment history once and asks, for each open invoice: *is there a successful
payment to this invoice's muxed address, in the right asset, for at least the
invoice amount, that no other invoice already claimed?*

Matching on the muxed id rather than on a memo is the whole point of giving each
invoice its own address: memos are user-supplied and easy to omit, while the id
is part of the address the client paid to and Horizon reports it as
``to_muxed_id``.
"""

from __future__ import annotations

from decimal import Decimal

from stellar_sdk import Server

from .assets import payment_asset
from .invoices import Invoice, InvoiceStore, now_iso
from .muxed import to_muxed


def record_ledger(server: Server | None, record: dict) -> int | None:
    """The ledger a payment landed in.

    Horizon omits ``ledger`` from payment records but the paging token is
    ``<ledger>-<operation index>``, so it can be derived without another call.
    """

    if record.get("ledger") is not None:
        try:
            return int(record["ledger"])
        except (TypeError, ValueError):
            return None
    token = str(record.get("paging_token") or "")
    if "-" in token:
        head = token.split("-", 1)[0]
        if head.isdigit():
            return int(head)
    if server is not None and record.get("transaction_hash"):
        try:
            return int(server.transactions().transaction(record["transaction_hash"]).call()["ledger"])
        except Exception:  # noqa: BLE001 - a missing ledger is reported as None, not fatal
            return None
    return None

PAYMENT_RECORD_TYPES = {
    "payment",
    "path_payment_strict_send",
    "path_payment_strict_receive",
}


def fetch_payments(server: Server, account_id: str, limit: int = 200) -> list[dict]:
    """The most recent payment records for an account, newest first."""

    page = (
        server.payments()
        .for_account(account_id)
        .order(desc=True)
        .limit(limit)
        .call()
    )
    return list(page["_embedded"]["records"])


def record_destination_id(record: dict) -> int | None:
    """The muxed id a payment was sent to, whatever form Horizon reported it in."""

    if record.get("to_muxed_id") is not None:
        try:
            return int(record["to_muxed_id"])
        except (TypeError, ValueError):  # pragma: no cover - Horizon is consistent
            return None
    to_muxed = record.get("to_muxed")
    if to_muxed:
        from .muxed import muxed_id_of

        return muxed_id_of(to_muxed)
    return None


def match_payment(
    invoice: Invoice,
    records: list[dict],
    merchant_public: str,
    claimed_hashes: set[str] | None = None,
) -> dict | None:
    """Return the payment record that settles ``invoice``, if one exists."""

    claimed_hashes = claimed_hashes or set()
    for record in records:
        if record.get("type") not in PAYMENT_RECORD_TYPES:
            continue
        if not record.get("transaction_successful", True):
            continue
        if record.get("to") != merchant_public and record.get("to_muxed") != to_muxed(
            merchant_public, invoice.muxed_id
        ):
            continue
        if record_destination_id(record) != invoice.muxed_id:
            continue
        if payment_asset(record) != invoice.asset:
            continue
        tx_hash = record.get("transaction_hash")
        if not tx_hash or tx_hash in claimed_hashes:
            continue
        try:
            paid = Decimal(str(record.get("amount", "0")))
        except Exception:  # noqa: BLE001 - malformed record is simply not a match
            continue
        if paid + Decimal("0.0000001") < invoice.amount_decimal:
            continue  # partial payment: keep the invoice open
        return record
    return None


def settlement_of(invoice: Invoice, record: dict, server: Server | None = None) -> dict:
    """The payment evidence stored on an invoice once it is settled."""

    paid = Decimal(str(record.get("amount", "0")))
    return {
        "tx_hash": record.get("transaction_hash"),
        "ledger": record_ledger(server, record),
        "paid_amount": str(paid),
        "asset": payment_asset(record),
        "payer": record.get("from"),
        "destination": record.get("to_muxed") or record.get("to"),
        "muxed_id": invoice.muxed_id,
        "created_at": record.get("created_at"),
        "reconciled_at": now_iso(),
        "overpaid_by": str(paid - invoice.amount_decimal) if paid > invoice.amount_decimal else "0",
    }


def reconcile_store(server: Server, store: InvoiceStore, merchant_public: str, limit: int = 200) -> list[dict]:
    """Settle every open invoice that has been paid. Returns the changes made."""

    invoices = store.all()
    records = fetch_payments(server, merchant_public, limit=limit)
    claimed = {
        invoice.payment["tx_hash"]
        for invoice in invoices
        if invoice.payment and invoice.payment.get("tx_hash")
    }

    changes: list[dict] = []
    for invoice in invoices:
        if not invoice.is_open:
            continue
        record = match_payment(invoice, records, merchant_public, claimed)
        if record is None:
            continue
        paid = Decimal(str(record.get("amount", "0")))
        invoice.status = "overpaid" if paid > invoice.amount_decimal else "paid"
        invoice.payment = settlement_of(invoice, record, server)
        store.update(invoice)
        claimed.add(record["transaction_hash"])
        changes.append(
            {
                "number": invoice.number,
                "status": invoice.status,
                "tx_hash": invoice.payment["tx_hash"],
                "paid_amount": invoice.payment["paid_amount"],
                "asset": invoice.asset,
            }
        )
    return changes
