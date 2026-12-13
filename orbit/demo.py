"""One command that proves the whole flow on Stellar testnet.

``orbit demo`` creates three throwaway accounts, issues a demo asset, posts the
liquidity a path payment needs, issues two invoices and pays them — one in XLM
(converted through the DEX, the interesting case) and one in the invoice asset
itself (the boring case every invoicing tool must also handle).  It then
reconciles from Horizon and verifies a receipt, printing every transaction hash
so a judge can open them in an explorer.

Nothing is mocked.  Every hash printed here comes from a submitted envelope.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from stellar_sdk import Keypair, Server

from . import keys, payments, receipts, refunds
from .assets import parse_asset, quantize_amount
from .config import Settings
from .invoices import InvoiceStore, create_invoice, payment_uri
from .quotes import wait_for_quote
from .reconcile import reconcile_store

DEFAULT_ASSET_CODE = "TUSDC"


@dataclass
class DemoRun:
    settings: Settings
    server: Server
    merchant: Keypair | None = None
    issuer: Keypair | None = None
    client: Keypair | None = None
    asset: str = ""
    store: InvoiceStore | None = None
    evidence: dict = field(default_factory=dict)

    def as_json(self) -> str:
        return json.dumps(self.evidence, indent=2, ensure_ascii=False)


def _step(evidence: dict, name: str, **payload) -> None:
    evidence.setdefault("steps", []).append({"step": name, **payload})
    print(f"  ✓ {name}" + (f" — {payload.get('tx_hash', '')}" if payload.get("tx_hash") else ""))


def run_demo(
    settings: Settings,
    *,
    amount: str = "250",
    asset_code: str = DEFAULT_ASSET_CODE,
    offer_price: str = "0.12",
) -> DemoRun:
    settings.ensure_dirs()
    server = payments.server_for(settings)
    run = DemoRun(settings=settings, server=server)
    run.evidence = {
        "network": settings.network,
        "horizon": settings.horizon_url,
        "asset_code": asset_code,
        "amount": amount,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "steps": [],
    }

    print(f"Orbit Invoice demo — {settings.network} ({settings.horizon_url})")

    # 1. accounts -----------------------------------------------------------
    run.issuer = keys.load_or_create(settings, "issuer")
    run.merchant = keys.load_or_create(settings, "merchant")
    run.client = keys.load_or_create(settings, "client")
    for role, keypair in (("issuer", run.issuer), ("merchant", run.merchant), ("client", run.client)):
        funded = payments.ensure_funded(server, settings, keypair)
        _step(run.evidence, f"account {role}", account=keypair.public_key, created=funded)
    run.evidence["accounts"] = {
        "issuer": run.issuer.public_key,
        "merchant": run.merchant.public_key,
        "client": run.client.public_key,
    }

    # 2. the asset a freelancer would invoice in -----------------------------
    run.asset = f"{asset_code}:{run.issuer.public_key}"
    trust = payments.ensure_trustline(server, settings, run.merchant, parse_asset(run.asset))
    _step(
        run.evidence,
        "merchant trustline",
        asset=run.asset,
        tx_hash=trust.hash if trust else None,
        note="trustline already existed" if trust is None else "created",
    )

    # 3. liquidity: the issuer sells the asset for XLM, so a client holding
    #    only XLM can still pay an invoice denominated in the asset.
    offer = payments.create_sell_offer(
        server,
        settings,
        run.issuer,
        selling=run.asset,
        buying="XLM",
        amount="10000",
        price=offer_price,
    )
    _step(
        run.evidence,
        "dex offer",
        selling=run.asset,
        buying="XLM",
        amount="10000",
        price=offer_price,
        tx_hash=offer.hash,
    )

    # 4. two invoices --------------------------------------------------------
    run.store = InvoiceStore(settings.invoices_path)
    invoice_xlm = create_invoice(
        run.store,
        amount=amount,
        asset=run.asset,
        client="Northwind Studio",
        description="Brand identity sprint — phase 1",
        due_date=None,
    )
    _step(
        run.evidence,
        "invoice issued (paid in XLM)",
        invoice=invoice_xlm.number,
        amount=invoice_xlm.amount,
        asset=invoice_xlm.asset,
        payment_address=invoice_xlm.payment_address(run.merchant.public_key),
    )

    invoice_direct = create_invoice(
        run.store,
        amount="40",
        asset=run.asset,
        client="Kite Logistics",
        description="Monthly retainer — December",
    )
    _step(
        run.evidence,
        "invoice issued (paid in the invoice asset)",
        invoice=invoice_direct.number,
        amount=invoice_direct.amount,
        asset=invoice_direct.asset,
        payment_address=invoice_direct.payment_address(run.merchant.public_key),
    )

    # 5. quote + path payment: client only holds XLM ------------------------
    quote = wait_for_quote(server, invoice_xlm.asset, invoice_xlm.amount, send_asset="XLM")
    _step(
        run.evidence,
        "quote from the order book",
        send_asset=quote.send_asset,
        send_amount=str(quote.send_amount),
        send_max=str(quote.send_max),
        destination_amount=str(quote.destination_amount),
        rate=str(quote.rate.quantize(Decimal("0.000001"))),
        path=list(quote.path),
    )
    invoice_xlm.quote = quote.as_dict()
    run.store.update(invoice_xlm)

    path_payment = payments.path_payment_exact_delivery(
        server,
        settings,
        run.client,
        destination=invoice_xlm.payment_address(run.merchant.public_key),
        send_asset=quote.send_asset,
        send_max=quote.send_max,
        destination_asset=invoice_xlm.asset,
        destination_amount=invoice_xlm.amount,
        path=list(quote.path),
        memo=invoice_xlm.memo(),
    )
    _step(run.evidence, "path payment submitted", tx_hash=path_payment.hash, ledger=path_payment.ledger)

    # 6. direct payment in the invoice asset --------------------------------
    client_trust = payments.ensure_trustline(server, settings, run.client, parse_asset(run.asset))
    _step(
        run.evidence,
        "client trustline",
        tx_hash=client_trust.hash if client_trust else None,
        note="trustline already existed" if client_trust is None else "created",
    )
    issuer_to_client = payments.issue_asset(
        server, settings, run.issuer, run.client.public_key, run.asset, "100"
    )
    _step(run.evidence, "client funded with the invoice asset", tx_hash=issuer_to_client.hash)
    direct = payments.send_payment(
        server,
        settings,
        run.client,
        destination=invoice_direct.payment_address(run.merchant.public_key),
        asset=invoice_direct.asset,
        amount=invoice_direct.amount,
        memo=invoice_direct.memo(),
    )
    _step(run.evidence, "direct payment submitted", tx_hash=direct.hash, ledger=direct.ledger)

    # 7. an overpayment, refunded on chain ----------------------------------
    invoice_over = create_invoice(
        run.store,
        amount="30",
        asset=run.asset,
        client="Mira Studio",
        description="Icon set — four icons",
    )
    over_payment = payments.send_payment(
        server,
        settings,
        run.client,
        destination=invoice_over.payment_address(run.merchant.public_key),
        asset=invoice_over.asset,
        amount="45",
        memo=invoice_over.memo(),
    )
    _step(
        run.evidence,
        "overpayment submitted (45 for a 30 invoice)",
        tx_hash=over_payment.hash,
        ledger=over_payment.ledger,
    )

    # 8. reconcile + receipt -------------------------------------------------
    changes = reconcile_store(server, run.store, run.merchant.public_key)
    for change in changes:
        _step(
            run.evidence,
            "reconciled",
            invoice=change["number"],
            status=change["status"],
            tx_hash=change["tx_hash"],
        )
    run.evidence["settlements"] = changes

    settled_over = run.store.get(invoice_over.number)
    refund = refunds.create_refund(server, settings, run.merchant, settled_over, memo=settled_over.memo())
    run.store.update(settled_over)
    _step(
        run.evidence,
        "overpayment refunded as a claimable balance",
        invoice=settled_over.number,
        amount=refund["amount"],
        tx_hash=refund["tx_hash"],
        balance_id=refund["balance_id"],
    )
    claim = refunds.claim_refund(server, settings, run.client, settled_over)
    settled_over.payment["refund"]["claimed_tx"] = claim.hash
    run.store.update(settled_over)
    _step(run.evidence, "refund claimed by the payer", invoice=settled_over.number, tx_hash=claim.hash)

    paid_invoice = run.store.get(invoice_xlm.number)
    receipt = receipts.build_receipt(
        paid_invoice,
        run.merchant.public_key,
        payment_uri(paid_invoice, run.merchant.public_key),
        settings.network,
        settings.explorer_tx(paid_invoice.payment["tx_hash"]) if paid_invoice.payment else None,
    )
    receipt_path = receipts.save_receipt(receipt, settings.receipts_dir)
    verification = receipts.verify_receipt(server, receipt)
    _step(
        run.evidence,
        "receipt issued and verified",
        receipt=str(receipt_path),
        ok=verification["ok"],
    )
    run.evidence["receipt"] = {
        "path": str(receipt_path),
        "checks": verification["checks"],
        "checksum": receipt["checksum"],
    }

    # 8. explorer-friendly summary ------------------------------------------
    tx_hashes: list[str] = []
    for entry in run.evidence["steps"]:
        tx_hash = entry.get("tx_hash")
        if tx_hash and tx_hash not in tx_hashes:
            tx_hashes.append(tx_hash)
    run.evidence["tx_hashes"] = tx_hashes
    run.evidence["explorer"] = [settings.explorer_tx(tx_hash) for tx_hash in tx_hashes]
    run.evidence["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    run.evidence["ok"] = verification["ok"] and len(changes) >= 3 and bool(claim.hash)

    evidence_path = Path(os.environ.get("ORBIT_EVIDENCE", settings.home / "demo-evidence.json"))
    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_path.write_text(run.as_json() + "\n", encoding="utf-8")
    print(f"\nEvidence: {evidence_path}")
    print(f"Receipt:  {receipt_path}")
    print(f"Result:   {'OK' if run.evidence['ok'] else 'INCOMPLETE'}")
    return run
