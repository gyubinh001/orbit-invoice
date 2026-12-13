import pytest

from orbit.assets import (
    AssetFormatError,
    asset_to_string,
    is_valid_amount,
    parse_asset,
    payment_asset,
    quantize_amount,
)

from tests.conftest import account

ISSUER = account(1)


def test_parse_native():
    asset = parse_asset("XLM")
    assert asset.is_native()
    assert asset_to_string(asset) == "XLM"


def test_parse_credit_asset_round_trip():
    asset = parse_asset(f"USDC:{ISSUER}")
    assert asset.code == "USDC"
    assert asset.issuer == ISSUER
    assert asset_to_string(asset) == f"USDC:{ISSUER}"


@pytest.mark.parametrize(
    "value",
    ["", "USDC", "USDC:", f"THIRTEENCHARS:{ISSUER}", "USDC:NOTANACCOUNT", f"USDC:{ISSUER}:extra"],
)
def test_parse_rejects_garbage(value):
    with pytest.raises(AssetFormatError):
        parse_asset(value)


def test_payment_asset_variants():
    assert payment_asset({"asset_type": "native"}) == "XLM"
    assert payment_asset({"asset_type": "credit_alphanum4", "asset_code": "USDC", "asset_issuer": ISSUER}) == f"USDC:{ISSUER}"
    assert payment_asset({}) == "XLM"


@pytest.mark.parametrize(
    "value,expected",
    [
        ("1", True),
        ("0.0000001", True),
        ("251.5", True),
        ("0", False),
        ("-1", False),
        ("1.00000001", False),
        ("abc", False),
        ("1000000000000", False),
    ],
)
def test_amount_validation(value, expected):
    assert is_valid_amount(value) is expected


def test_quantize_amount_rounds_to_seven_places():
    assert str(quantize_amount("1.23456789")) == "1.2345679"
    assert str(quantize_amount(2)) == "2.0000000"
