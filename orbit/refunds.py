"""Refunds for overpaid invoices, as claimable balances.

An invoice can be paid with more than it asked for — a client who sends a round
number, or a path payment that lands favourably. The merchant should not keep the
difference by accident, and asking the client to "send it back" is how small
businesses end up doing free bookkeeping.

Stellar's claimable balance is the right primitive: the merchant deposits the
excess and names the payer as the only claimant, so the money leaves the
merchant's balance immediately but can only be claimed by that client. The
balance id is recorded on the invoice, so reconciliation and the receipt can
show both sides.
"""

from __future__ import annotations

from decimal import Decimal

from stellar_sdk import Claimant, Keypair, Server

from .assets import parse_asset, quantize_amount
from .config import Settings
from .invoices import Invoice
from .payments import Submitted, builder_for, submit


class RefundError(RuntimeError):
    """Raised when a refund cannot be computed or issued."""


def refundable_amount(invoice: Invoice) -> Decimal:
    """How much of an overpayment is owed back to the payer."""

    if not invoice.payment:
        raise RefundError(f"{invoice.number} has no settlement yet")
    if invoice.status != "overpaid":
        raise RefundError(f"{invoice.number} is not overpaid (status: {invoice.status})")
    overpaid = Decimal(str(invoice.payment.get("overpaid_by", "0")))
    if overpaid <= 0:
        raise RefundError(f"{invoice.number} records no overpayment")
    if invoice.payment.get("refund"):
        raise RefundError(f"{invoice.number} was already refunded")
    payer = invoice.payment.get("payer")
    if not payer:
        raise RefundError("the settlement does not record who paid")
    return quantize_amount(overpaid)


def _balance_id_of(server: Server, tx_hash: str, asset: str, amount: str, claimant: str) -> str:
    """Find the balance a create-claimable-balance transaction produced.

    Horizon does not put the balance id in the operation record, so the obalances
    endpoint is searched: same asset, same amount, the same single claimant, still
    unclaimed (an unclaimed balance is exactly what a fresh refund is).
    """

    records = (
        server.claimable_balances()
        .for_asset(parse_asset(asset))
        .for_claimant(claimant)
        .order(desc=True)
        .limit(20)
        .call()["_embedded"]["records"]
    )
    for record in records:
        if str(record.get("amount")) != amount:
            continue
        if len(record.get("claimants", [])) != 1:
            continue
        if record["claimants"][0].get("destination") != claimant:
            continue
        balance_id = record.get("id") or record["_links"]["self"]["href"].rsplit("/", 1)[-1]
        return balance_id
    raise RefundError(
        f"created the balance in {tx_hash} but Horizon does not list it yet; "
        "retry in a few seconds — the invoice is still owed the refund"
    )


def create_refund(
    server: Server,
    settings: Settings,
    merchant: Keypair,
    invoice: Invoice,
    memo: str | None = None,
) -> dict:
    """Deposit the overpayment as a claimable balance for the payer."""

    amount = refundable_amount(invoice)
    claimant = invoice.payment["payer"]
    builder = builder_for(server, settings, merchant).append_create_claimable_balance_op(
        asset=parse_asset(invoice.asset),
        amount=str(amount),
        claimants=[Claimant(destination=claimant, predicate=None)],
    )
    if memo:
        builder.add_text_memo(memo[:28])
    result: Submitted = submit(server, builder, [merchant])
    balance_id = _balance_id_of(server, result.hash, invoice.asset, str(amount), claimant)
    refund = {
        "tx_hash": result.hash,
        "balance_id": balance_id,
        "amount": str(amount),
        "asset": invoice.asset,
        "claimant": claimant,
        "claimed_tx": None,
    }
    invoice.payment = {**invoice.payment, "refund": refund}
    return refund


def claim_refund(server: Server, settings: Settings, keypair: Keypair, invoice: Invoice) -> Submitted:
    """Claimant side: take the balance the merchant left for you."""

    refund = (invoice.payment or {}).get("refund")
    if not refund:
        raise RefundError(f"{invoice.number} has no refund to claim")
    if refund.get("claimed_tx"):
        raise RefundError(f"{invoice.number} was already refunded on {refund['claimed_tx']}")
    builder = builder_for(server, settings, keypair).append_claim_claimable_balance_op(balance_id=refund["balance_id"])
    return submit(server, builder, [keypair])
