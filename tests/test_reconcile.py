import pytest

from orbit.invoices import InvoiceStore, create_invoice
from orbit.reconcile import (
    fetch_payments,
    match_payment,
    reconcile_store,
    record_destination_id,
    settlement_of,
)
from tests.conftest import account, FakeServer, payment_record

ISSUER = account(1)
ASSET = f"TUSDC:{ISSUER}"
MERCHANT = account(2)


@pytest.fixture()
def store(settings):
    return InvoiceStore(settings.invoices_path)


def _invoice(store):
    return create_invoice(store, amount="250", asset=ASSET, client="Acme")


def test_record_destination_id_forms():
    assert record_destination_id({"to_muxed_id": "42"}) == 42
    assert record_destination_id({"to_muxed": None}) is None


def test_match_on_muxed_id_and_asset(store):
    invoice = _invoice(store)
    records = [payment_record(to=MERCHANT, to_muxed_id=invoice.muxed_id, amount="250.0000000", asset=ASSET)]
    assert match_payment(invoice, records, MERCHANT) is records[0]


def test_ignores_other_invoices(store):
    invoice = _invoice(store)
    other = _invoice(store)
    records = [payment_record(to=MERCHANT, to_muxed_id=other.muxed_id, amount="250", asset=ASSET)]
    assert match_payment(invoice, records, MERCHANT) is None


def test_ignores_wrong_asset(store):
    invoice = _invoice(store)
    records = [payment_record(to=MERCHANT, to_muxed_id=invoice.muxed_id, amount="250", asset="EVIL:" + ISSUER)]
    assert match_payment(invoice, records, MERCHANT) is None


def test_ignores_partial_payment(store):
    invoice = _invoice(store)
    records = [payment_record(to=MERCHANT, to_muxed_id=invoice.muxed_id, amount="100", asset=ASSET)]
    assert match_payment(invoice, records, MERCHANT) is None


def test_ignores_failed_transaction(store):
    invoice = _invoice(store)
    records = [payment_record(to=MERCHANT, to_muxed_id=invoice.muxed_id, amount="250", asset=ASSET, successful=False)]
    assert match_payment(invoice, records, MERCHANT) is None


def test_ignores_already_claimed_tx(store):
    invoice = _invoice(store)
    records = [payment_record(to=MERCHANT, to_muxed_id=invoice.muxed_id, amount="250", asset=ASSET, tx_hash="abc")]
    assert match_payment(invoice, records, MERCHANT, claimed_hashes={"abc"}) is None


def test_overpayment_is_recorded(store):
    invoice = _invoice(store)
    record = payment_record(to=MERCHANT, to_muxed_id=invoice.muxed_id, amount="260", asset=ASSET)
    settlement = settlement_of(invoice, record)
    assert settlement["overpaid_by"] == "10.0000000"
    assert settlement["muxed_id"] == invoice.muxed_id


def test_reconcile_store_marks_paid(store):
    invoice = _invoice(store)
    record = payment_record(
        to=MERCHANT,
        to_muxed_id=invoice.muxed_id,
        amount="250.0000000",
        asset=ASSET,
        tx_hash="a" * 64,
        ledger=999,
    )
    changes = reconcile_store(FakeServer(payments=[record]), store, MERCHANT)
    assert changes == [
        {
            "number": invoice.number,
            "status": "paid",
            "tx_hash": "a" * 64,
            "paid_amount": "250.0000000",
            "asset": ASSET,
        }
    ]
    stored = store.get(invoice.number)
    assert stored.status == "paid"
    assert stored.payment["ledger"] == 999
    # A second pass must not re-apply the same transaction.
    assert reconcile_store(FakeServer(payments=[record]), store, MERCHANT) == []


def test_reconcile_marks_overpaid(store):
    invoice = _invoice(store)
    record = payment_record(to=MERCHANT, to_muxed_id=invoice.muxed_id, amount="300", asset=ASSET, tx_hash="b" * 64)
    changes = reconcile_store(FakeServer(payments=[record]), store, MERCHANT)
    assert changes[0]["status"] == "overpaid"


def test_reconcile_leaves_unpaid_invoices_alone(store):
    _invoice(store)
    assert reconcile_store(FakeServer(payments=[]), store, MERCHANT) == []


def test_fetch_payments_unwraps_horizon_page():
    record = payment_record(to=MERCHANT, to_muxed_id=1, amount="1", asset=ASSET)
    assert fetch_payments(FakeServer(payments=[record]), MERCHANT) == [record]
