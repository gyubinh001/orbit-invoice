from decimal import Decimal

import pytest

from orbit.quotes import (
    NoPathError,
    Quote,
    QuoteDriftError,
    check_drift,
    quote_from_dict,
    quote_to_deliver,
)
from tests.conftest import account, FakeServer

ISSUER = account(1)
ASSET = f"TUSDC:{ISSUER}"


def record(source_amount: str, path=None):
    return {
        "source_amount": source_amount,
        "destination_amount": "250.0000000",
        "path": path or [],
    }


def test_quote_picks_cheapest_route():
    server = FakeServer(paths=[record("31.0"), record("30.25"), record("33.0")])
    quote = quote_to_deliver(server, ASSET, "250", send_asset="XLM", slippage_bps=100)
    assert quote.send_amount == Decimal("30.2500000")
    assert quote.send_max == Decimal("30.5525000")
    assert quote.destination_amount == Decimal("250.0000000")
    assert quote.rate > 8


def test_quote_includes_path_hops():
    hop = [{"asset_type": "credit_alphanum4", "asset_code": "EURC", "asset_issuer": ISSUER}]
    server = FakeServer(paths=[record("30.0", hop)])
    quote = quote_to_deliver(server, ASSET, "250", send_asset="USDC:" + ISSUER)
    assert quote.path == (f"EURC:{ISSUER}",)
    assert quote.as_dict()["path"] == [f"EURC:{ISSUER}"]


def test_same_asset_needs_no_path():
    server = FakeServer(paths=[])
    quote = quote_to_deliver(server, ASSET, "12.5", send_asset=ASSET)
    assert quote.send_amount == Decimal("12.5000000")
    assert quote.path == ()


def test_no_liquidity_raises_with_actionable_message():
    server = FakeServer(paths=[])
    with pytest.raises(NoPathError) as excinfo:
        quote_to_deliver(server, ASSET, "250")
    assert "order-book path" in str(excinfo.value)


def _quote(send: str, dest_asset: str = ASSET, send_asset: str = "XLM") -> Quote:
    return Quote(
        send_asset=send_asset,
        send_amount=Decimal(send),
        destination_asset=dest_asset,
        destination_amount=Decimal("250"),
    )


def test_drift_within_limit_passes():
    check_drift(_quote("30"), _quote("30.2"))


def test_drift_beyond_limit_raises():
    with pytest.raises(QuoteDriftError):
        check_drift(_quote("30"), _quote("31"))


def test_drift_between_assets_raises():
    with pytest.raises(QuoteDriftError):
        check_drift(_quote("30"), _quote("30", dest_asset="XLM"))


def test_stored_quote_round_trips_through_dict():
    original = quote_to_deliver(FakeServer(paths=[record("30.0")]), ASSET, "250")
    restored = quote_from_dict(original.as_dict())
    assert restored.send_amount == original.send_amount
    assert restored.send_max == original.send_max
    assert restored.destination_asset == original.destination_asset
    assert restored.quoted_at == original.quoted_at
    check_drift(original, restored)  # a stored quote compared with itself never drifts


def test_quote_dict_is_json_ready():
    payload = _quote("30").as_dict()
    assert payload["send_max"] == "30.3000000"
    assert payload["slippage_bps"] == 100
    assert "quoted_at" in payload
