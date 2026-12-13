"""Asset helpers.

Assets travel through the app in one string form, ``XLM`` or
``CODE:ISSUER``, which is also what an invoice file stores.  Horizon returns
them split across ``asset_type`` / ``asset_code`` / ``asset_issuer`` fields, so
everything that compares an invoice with a payment goes through
:func:`asset_to_string` and :func:`payment_asset`.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from stellar_sdk import Asset

NATIVE = "XLM"


class AssetFormatError(ValueError):
    """Raised when an asset string cannot be understood."""


def parse_asset(value: str) -> Asset:
    """``"XLM"`` -> native asset, ``"USDC:GABC..."`` -> credit asset."""

    text = (value or "").strip()
    if not text:
        raise AssetFormatError("asset is empty")
    if text.upper() == NATIVE:
        return Asset.native()
    parts = text.split(":")
    if len(parts) != 2:
        raise AssetFormatError(
            f"asset {value!r} must be 'XLM' or 'CODE:ISSUER' (an issuer starting with G)"
        )
    code, issuer = parts[0].strip(), parts[1].strip()
    if not 1 <= len(code) <= 12:
        raise AssetFormatError(f"asset code {code!r} must be 1-12 characters")
    if not issuer.startswith("G") or len(issuer) != 56:
        raise AssetFormatError(f"issuer {issuer!r} is not a Stellar account id (G...)")
    return Asset(code, issuer)


def asset_to_string(asset: Asset) -> str:
    if asset.is_native():
        return NATIVE
    return f"{asset.code}:{asset.issuer}"


def payment_asset(record: dict) -> str:
    """Asset of a Horizon payment record, in the same ``CODE:ISSUER`` form."""

    asset_type = record.get("asset_type")
    if asset_type in (None, "native"):
        return NATIVE
    code = record.get("asset_code") or ""
    issuer = record.get("asset_issuer") or ""
    if not code or not issuer:
        return "?"
    return f"{code}:{issuer}"


def is_valid_amount(value: str | Decimal) -> bool:
    """Stellar amounts are positive, 7 decimal places, at most 7 + 12 digits."""

    try:
        amount = Decimal(str(value))
    except Exception:  # noqa: BLE001 - any parse failure means invalid
        return False
    if not amount.is_finite() or amount <= 0:
        return False
    exponent = amount.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -7:
        return False
    if amount >= Decimal("1000000000000"):  # 1e12, Horizon rejects above 1e12-1
        return False
    return True


def quantize_amount(value: str | Decimal) -> Decimal:
    """Round to Stellar's 7 decimal places; reject anything that is not a number."""

    try:
        return Decimal(str(value)).quantize(Decimal("0.0000001"))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{value!r} is not a valid amount") from exc
