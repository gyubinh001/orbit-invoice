from decimal import Decimal

import pytest

from orbit.invoices import Invoice
from orbit.refunds import RefundError, refundable_amount
from tests.conftest import account

ASSET = "TUSDC:" + account(1)


def make(status="overpaid", overpaid="15.0000000", payer="GCLIENT", refund=None):
    invoice = Invoice(number="INV-2026-0001", muxed_id=1, amount="30", asset=ASSET)
    invoice.status = status
    invoice.payment = {
        "tx_hash": "a" * 64,
        "paid_amount": "45.0000000",
        "overpaid_by": overpaid,
        "payer": payer,
    }
    if refund:
        invoice.payment["refund"] = refund
    return invoice


def test_refund_amount_is_the_overpayment():
    assert refundable_amount(make()) == Decimal("15.0000000")


def test_refuses_invoice_that_is_not_overpaid():
    with pytest.raises(RefundError, match="not overpaid"):
        refundable_amount(make(status="paid", overpaid="0"))


def test_refuses_second_refund():
    with pytest.raises(RefundError, match="already refunded"):
        refundable_amount(make(refund={"tx_hash": "b" * 64}))


def test_refuses_without_settlement():
    invoice = Invoice(number="INV-2026-0002", muxed_id=2, amount="30", asset=ASSET)
    with pytest.raises(RefundError, match="no settlement"):
        refundable_amount(invoice)


def test_refuses_when_payer_is_unknown():
    invoice = make()
    invoice.payment["payer"] = None
    with pytest.raises(RefundError, match="who paid"):
        refundable_amount(invoice)
