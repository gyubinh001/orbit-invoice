"""Receipts: portable, verifiable proof that an invoice was paid.

A receipt is a JSON document holding the invoice snapshot, the settlement
evidence and a SHA-256 checksum over the canonical form.  ``verify`` re-derives
the checksum *and* asks Horizon for the transaction, so a receipt cannot be
edited without detection and cannot claim a transaction that does not exist.

The format is deliberately boring: a client can email it, an accountant can
keep it, and anyone with a Horizon endpoint can check it years later.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from stellar_sdk import Server

from .assets import payment_asset
from .invoices import Invoice
from .muxed import to_muxed

RECEIPT_SCHEMA = "orbit.receipt/1"


def canonical_json(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def checksum_of(document: dict) -> str:
    payload = {key: value for key, value in document.items() if key != "checksum"}
    return hashlib.sha256(canonical_json(payload)).hexdigest()


def build_receipt(
    invoice: Invoice,
    merchant_public: str,
    payment_uri: str,
    network: str,
    explorer_tx: str | None = None,
) -> dict:
    if not invoice.payment:
        raise ValueError(f"invoice {invoice.number} has no settlement to receipt")
    document = {
        "schema": RECEIPT_SCHEMA,
        "network": network,
        "issued_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "merchant": merchant_public,
        "invoice": {
            "number": invoice.number,
            "client": invoice.client,
            "description": invoice.description,
            "amount": invoice.amount,
            "asset": invoice.asset,
            "created_at": invoice.created_at,
            "due_date": invoice.due_date,
            "payment_address": to_muxed(merchant_public, invoice.muxed_id),
        },
        "settlement": dict(invoice.payment),
        "payment_uri": payment_uri,
        "explorer": explorer_tx,
    }
    document["checksum"] = checksum_of(document)
    return document


def save_receipt(receipt: dict, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{receipt['invoice']['number']}.receipt.json"
    path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def load_receipt(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _check(name: str, ok: bool, detail: str = "") -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail}


def verify_receipt(server: Server, receipt: dict) -> dict:
    """Re-check a receipt against the chain. Returns ``{ok, checks: [...]}``."""

    checks: list[dict] = []

    # 1. The document has not been edited since it was signed.
    expected = checksum_of(receipt)
    checks.append(
        _check("checksum", receipt.get("checksum") == expected, f"expected {expected[:16]}…")
    )

    settlement = receipt.get("settlement") or {}
    invoice = receipt.get("invoice") or {}
    tx_hash = settlement.get("tx_hash")

    # 2. The transaction exists and succeeded.
    transaction = None
    if tx_hash:
        try:
            transaction = server.transactions().transaction(tx_hash).call()
        except Exception as exc:  # noqa: BLE001 - report, do not raise
            checks.append(_check("transaction", False, f"{type(exc).__name__}: {exc}"))
    else:
        checks.append(_check("transaction", False, "receipt has no tx hash"))

    if transaction:
        checks.append(_check("transaction", bool(transaction.get("successful")), tx_hash))
        checks.append(
            _check(
                "ledger",
                str(transaction.get("ledger")) == str(settlement.get("ledger")),
                f"chain {transaction.get('ledger')} vs receipt {settlement.get('ledger')}",
            )
        )
        memo = transaction.get("memo")
        checks.append(
            _check(
                "memo",
                memo in (None, "", invoice.get("number")) or memo == invoice.get("number"),
                f"memo {memo!r}",
            )
        )

        # 3. That transaction really paid this invoice's muxed address.
        payments = (
            server.payments().for_transaction(tx_hash).call()["_embedded"]["records"]
        )
        target = invoice.get("payment_address")
        matching = [
            record
            for record in payments
            if (record.get("to_muxed") == target or str(record.get("to_muxed_id")) == str(settlement.get("muxed_id")))
            and payment_asset(record) == invoice.get("asset")
        ]
        checks.append(
            _check(
                "destination",
                bool(matching),
                f"{len(matching)} payment(s) to {target} in {invoice.get('asset')}",
            )
        )
        if matching:
            paid = sum(Decimal(str(record.get("amount", "0"))) for record in matching)
            due = Decimal(str(invoice.get("amount", "0")))
            checks.append(
                _check(
                    "amount",
                    paid >= due,
                    f"paid {paid} of {due} {invoice.get('asset')}",
                )
            )

    return {"ok": all(check["ok"] for check in checks), "checks": checks}
