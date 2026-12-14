from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from orbit.invoices import (
    Invoice,
    InvoiceError,
    InvoiceStore,
    create_invoice,
    payment_uri,
)

from tests.conftest import account

ISSUER = account(1)
MERCHANT = account(2)
ASSET = f"TUSDC:{ISSUER}"


@pytest.fixture()
def store(settings):
    return InvoiceStore(settings.invoices_path)


def test_create_and_reload(store):
    invoice = create_invoice(store, amount="250", asset=ASSET, client="Northwind")
    assert invoice.number.endswith("0001")
    assert invoice.status == "pending"
    assert invoice.amount == "250.0000000"

    reloaded = InvoiceStore(store.path).get(invoice.number)
    assert reloaded.muxed_id == invoice.muxed_id
    assert isinstance(reloaded.muxed_id, int)
    assert reloaded.client == "Northwind"


def test_numbers_increment_and_ids_are_unique(store):
    numbers, ids = set(), set()
    for _ in range(5):
        invoice = create_invoice(store, amount="10", asset=ASSET)
        numbers.add(invoice.number)
        ids.add(invoice.muxed_id)
    assert len(numbers) == 5
    assert len(ids) == 5
    assert sorted(numbers)[-1].endswith("0005")


def test_store_survives_reopen_with_unicode(store):
    create_invoice(store, amount="12.5", asset=ASSET, client="한빛 스튜디오", description="브랜딩 1차")
    raw = store.path.read_text(encoding="utf-8")
    assert "한빛 스튜디오" in raw
    assert store.all()[0].client == "한빛 스튜디오"


def test_payment_address_is_muxed(store):
    invoice = create_invoice(store, amount="1", asset=ASSET)
    address = invoice.payment_address(MERCHANT)
    assert address.startswith("M")
    assert len({invoice.payment_address(MERCHANT), create_invoice(store, amount="1", asset=ASSET).payment_address(MERCHANT)}) == 2


def test_payment_uri_contains_everything_a_wallet_needs(store):
    invoice = create_invoice(store, amount="250", asset=ASSET, client="Acme")
    uri = payment_uri(invoice, MERCHANT)
    assert uri.startswith("web+stellar:pay?")
    assert "destination=M" in uri
    assert "amount=250" in uri
    assert "asset_code=TUSDC" in uri
    assert f"asset_issuer={ISSUER}" in uri
    assert f"memo={invoice.number}" in uri


def test_native_asset_uri_has_no_issuer(store):
    invoice = create_invoice(store, amount="5", asset="XLM")
    uri = payment_uri(invoice, MERCHANT)
    assert "asset_code=XLM" in uri
    assert "asset_issuer" not in uri


def test_memo_always_fits_28_bytes():
    long_number = "INV-" + "9" * 40
    invoice = Invoice(number=long_number, muxed_id=1, amount="1", asset=ASSET)
    assert len(invoice.memo().encode("utf-8")) <= 28


def test_overdue():
    # is_overdue() compares against the UTC date, so the test has to use the same
    # clock: with a local date the assertion flips for any timezone east of UTC
    # between midnight and the UTC rollover.
    today = datetime.now(timezone.utc).date()
    invoice = Invoice(
        number="INV-2026-9000",
        muxed_id=2,
        amount="1",
        asset=ASSET,
        due_date=(today - timedelta(days=1)).isoformat(),
    )
    assert invoice.is_overdue()
    future = Invoice(number="INV-2026-9001", muxed_id=3, amount="1", asset=ASSET, due_date=(today + timedelta(days=3)).isoformat())
    assert not future.is_overdue()


@pytest.mark.parametrize("bad_amount", ["0", "-5", "1.12345678", "x"])
def test_rejects_bad_amounts(store, bad_amount):
    with pytest.raises(InvoiceError):
        create_invoice(store, amount=bad_amount, asset=ASSET)


def test_rejects_bad_asset(store):
    with pytest.raises(Exception):
        create_invoice(store, amount="1", asset="NOTANASSET")


def test_duplicate_number_refused(store):
    invoice = create_invoice(store, amount="1", asset=ASSET)
    with pytest.raises(InvoiceError):
        store.add(invoice)


def test_update_and_get(store):
    invoice = create_invoice(store, amount="1", asset=ASSET)
    invoice.status = "paid"
    invoice.payment = {"tx_hash": "abc", "paid_amount": "1.0000000"}
    store.update(invoice)
    assert store.get(invoice.number).status == "paid"
    assert store.get(invoice.number.lower()).payment["tx_hash"] == "abc"


def test_amount_is_decimal_safe():
    invoice = Invoice(number="INV-2026-1", muxed_id=1, amount="0.1", asset=ASSET)
    assert invoice.amount_decimal == Decimal("0.1")
