import copy
import json

import pytest

from orbit.invoices import InvoiceStore, create_invoice, payment_uri
from orbit.receipts import build_receipt, checksum_of, load_receipt, save_receipt, verify_receipt
from tests.conftest import account, FakeServer, payment_record, transaction_record

ISSUER = account(1)
ASSET = f"TUSDC:{ISSUER}"
MERCHANT = account(2)
TX = "c" * 64


def _paid_invoice(store):
    invoice = create_invoice(store, amount="250", asset=ASSET, client="Acme")
    invoice.status = "paid"
    invoice.payment = {
        "tx_hash": TX,
        "ledger": 1234,
        "paid_amount": "250.0000000",
        "asset": ASSET,
        "payer": "GCLIENT",
        "destination": invoice.payment_address(MERCHANT),
        "muxed_id": invoice.muxed_id,
        "created_at": "2026-12-15T01:05:00Z",
        "reconciled_at": "2026-12-15T01:05:03Z",
        "overpaid_by": "0",
    }
    store.update(invoice)
    return invoice


def _server(invoice, *, amount="250.0000000", ledger=1234, memo=None, successful=True):
    record = payment_record(to=MERCHANT, to_muxed_id=invoice.muxed_id, amount=amount, asset=ASSET, tx_hash=TX, ledger=ledger)
    record["to_muxed"] = invoice.payment_address(MERCHANT)
    return FakeServer(
        transactions={TX: transaction_record(TX, ledger=ledger, memo=memo or invoice.number, successful=successful)},
        tx_payments={TX: [record]},
    )


def test_receipt_round_trip_and_verify(settings):
    store = InvoiceStore(settings.invoices_path)
    invoice = _paid_invoice(store)
    receipt = build_receipt(invoice, MERCHANT, payment_uri(invoice, MERCHANT), "testnet")

    path = save_receipt(receipt, settings.receipts_dir)
    loaded = load_receipt(path)
    assert loaded["schema"] == "orbit.receipt/1"
    assert loaded["checksum"] == receipt["checksum"]

    result = verify_receipt(_server(invoice), loaded)
    assert result["ok"], result
    names = {check["name"] for check in result["checks"]}
    assert {"checksum", "transaction", "ledger", "destination", "amount"} <= names


def test_tampering_breaks_checksum(settings):
    store = InvoiceStore(settings.invoices_path)
    invoice = _paid_invoice(store)
    receipt = build_receipt(invoice, MERCHANT, payment_uri(invoice, MERCHANT), "testnet")

    tampered = copy.deepcopy(receipt)
    tampered["invoice"]["amount"] = "25.0000000"
    assert checksum_of(tampered) != tampered["checksum"]
    assert verify_receipt(_server(invoice), tampered)["ok"] is False


def test_missing_transaction_fails(settings):
    store = InvoiceStore(settings.invoices_path)
    invoice = _paid_invoice(store)
    receipt = build_receipt(invoice, MERCHANT, payment_uri(invoice, MERCHANT), "testnet")

    empty = FakeServer(transactions={}, tx_payments={})
    result = verify_receipt(empty, receipt)
    assert result["ok"] is False
    assert any(check["name"] == "transaction" and not check["ok"] for check in result["checks"])


def test_short_payment_fails_amount_check(settings):
    store = InvoiceStore(settings.invoices_path)
    invoice = _paid_invoice(store)
    receipt = build_receipt(invoice, MERCHANT, payment_uri(invoice, MERCHANT), "testnet")

    result = verify_receipt(_server(invoice, amount="200.0000000"), receipt)
    assert result["ok"] is False
    assert any(check["name"] == "amount" and not check["ok"] for check in result["checks"])


def test_ledger_mismatch_fails(settings):
    store = InvoiceStore(settings.invoices_path)
    invoice = _paid_invoice(store)
    receipt = build_receipt(invoice, MERCHANT, payment_uri(invoice, MERCHANT), "testnet")

    result = verify_receipt(_server(invoice, ledger=4321), receipt)
    assert result["ok"] is False
    assert any(check["name"] == "ledger" and not check["ok"] for check in result["checks"])


def test_receipt_requires_settlement(settings):
    store = InvoiceStore(settings.invoices_path)
    invoice = create_invoice(store, amount="1", asset=ASSET)
    with pytest.raises(ValueError):
        build_receipt(invoice, MERCHANT, payment_uri(invoice, MERCHANT), "testnet")


def test_receipt_json_is_stable(settings):
    store = InvoiceStore(settings.invoices_path)
    invoice = _paid_invoice(store)
    receipt = build_receipt(invoice, MERCHANT, payment_uri(invoice, MERCHANT), "testnet")
    assert json.loads(json.dumps(receipt))["checksum"] == receipt["checksum"]
