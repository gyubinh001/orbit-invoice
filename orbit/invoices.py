"""Invoices and the JSON file they live in.

An invoice is a small record plus everything needed to pay it:

* ``number``   human reference (``INV-2026-0001``), also used as the memo
* ``muxed_id`` the 64-bit id packed into the invoice's payment address
* ``amount`` / ``asset`` what must arrive, exactly
* ``status``   ``pending`` | ``paid`` | ``overpaid`` (set by reconciliation)

Nothing here talks to the network, which keeps the model testable and lets the
dashboard read a store without a Horizon connection.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode

from .assets import NATIVE, is_valid_amount, parse_asset, quantize_amount
from .muxed import new_muxed_id, to_muxed

SCHEMA_VERSION = 1
STATUSES = ("pending", "paid", "overpaid", "cancelled")

MEMO_LIMIT = 28  # Stellar text memo limit, in bytes


class InvoiceError(ValueError):
    """Raised for invalid invoice input or lookups."""


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class Invoice:
    number: str
    muxed_id: int
    amount: str
    asset: str
    client: str = ""
    description: str = ""
    created_at: str = field(default_factory=now_iso)
    due_date: str | None = None
    status: str = "pending"
    payment: dict | None = None
    quote: dict | None = None

    # -- lifecycle ---------------------------------------------------------
    def __post_init__(self) -> None:
        raw = str(self.amount)
        if not is_valid_amount(raw):
            raise InvoiceError(
                f"amount {raw!r} is not a valid Stellar amount "
                "(positive, at most 7 decimal places, below 1e12)"
            )
        self.amount = str(quantize_amount(raw))
        parse_asset(self.asset)  # validates
        if self.status not in STATUSES:
            raise InvoiceError(f"status {self.status!r} is not one of {STATUSES}")

    @property
    def amount_decimal(self) -> Decimal:
        return Decimal(self.amount)

    @property
    def is_open(self) -> bool:
        return self.status == "pending"

    def payment_address(self, merchant_public: str) -> str:
        return to_muxed(merchant_public, self.muxed_id)

    def memo(self) -> str:
        """A text memo that always fits Stellar's 28-byte limit."""

        return self.number.encode("utf-8")[:MEMO_LIMIT].decode("utf-8", "ignore")

    def is_overdue(self, today: date | None = None) -> bool:
        if not self.due_date:
            return False
        today = today or datetime.now(timezone.utc).date()
        try:
            return date.fromisoformat(self.due_date) < today
        except ValueError:
            return False

    def to_dict(self) -> dict:
        data = asdict(self)
        data["muxed_id"] = str(self.muxed_id)  # JSON numbers lose 64-bit precision
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Invoice":
        payload = dict(data)
        payload["muxed_id"] = int(payload["muxed_id"])
        return cls(**{k: v for k, v in payload.items() if k in cls.__dataclass_fields__})


def payment_uri(invoice: Invoice, merchant_public: str, message: str | None = None) -> str:
    """A SEP-0007 ``web+stellar:pay`` URI a wallet can open directly."""

    params: dict[str, str] = {
        "destination": invoice.payment_address(merchant_public),
        "amount": invoice.amount,
        "memo": invoice.memo(),
        "memo_type": "text",
    }
    asset = parse_asset(invoice.asset)
    if not asset.is_native():
        params["asset_code"] = asset.code
        params["asset_issuer"] = asset.issuer
    else:
        params["asset_code"] = NATIVE
    if invoice.client:
        params["msg"] = (message or f"Invoice {invoice.number} for {invoice.client}")[:200]
    return "web+stellar:pay?" + urlencode(params)


class InvoiceStore:
    """A tiny, atomic JSON store — one file, no database, easy to inspect."""

    def __init__(self, path: Path):
        self.path = Path(path)

    # -- io ----------------------------------------------------------------
    def _empty(self) -> dict:
        return {"schema": SCHEMA_VERSION, "invoices": []}

    def read_raw(self) -> dict:
        if not self.path.exists():
            return self._empty()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:  # pragma: no cover - corrupt file
            raise InvoiceError(f"{self.path} is not valid JSON: {exc}") from exc
        if data.get("schema") != SCHEMA_VERSION:
            raise InvoiceError(f"unsupported store schema {data.get('schema')!r}")
        return data

    def _write_raw(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, self.path)

    # -- queries -----------------------------------------------------------
    def all(self) -> list[Invoice]:
        invoices = [Invoice.from_dict(row) for row in self.read_raw()["invoices"]]
        return sorted(invoices, key=lambda inv: inv.created_at, reverse=True)

    def get(self, number: str) -> Invoice:
        for invoice in self.all():
            if invoice.number.lower() == number.lower():
                return invoice
        raise InvoiceError(f"no invoice {number!r}")

    def next_number(self) -> str:
        year = datetime.now(timezone.utc).year
        prefix = f"INV-{year}-"
        highest = 0
        for invoice in self.all():
            if invoice.number.startswith(prefix):
                try:
                    highest = max(highest, int(invoice.number[len(prefix) :]))
                except ValueError:
                    continue
        return f"{prefix}{highest + 1:04d}"

    def used_muxed_ids(self) -> set[int]:
        return {invoice.muxed_id for invoice in self.all()}

    # -- mutations ---------------------------------------------------------
    def add(self, invoice: Invoice) -> Invoice:
        data = self.read_raw()
        if any(row["number"] == invoice.number for row in data["invoices"]):
            raise InvoiceError(f"invoice {invoice.number} already exists")
        data["invoices"].append(invoice.to_dict())
        self._write_raw(data)
        return invoice

    def update(self, invoice: Invoice) -> Invoice:
        data = self.read_raw()
        for index, row in enumerate(data["invoices"]):
            if row["number"] == invoice.number:
                data["invoices"][index] = invoice.to_dict()
                self._write_raw(data)
                return invoice
        raise InvoiceError(f"no invoice {invoice.number!r}")

    def replace_all(self, invoices: list[Invoice]) -> None:
        data = self._empty()
        data["invoices"] = [invoice.to_dict() for invoice in invoices]
        self._write_raw(data)


def create_invoice(
    store: InvoiceStore,
    amount: str | Decimal,
    asset: str,
    client: str = "",
    description: str = "",
    due_date: str | None = None,
) -> Invoice:
    """Build and persist a new invoice with a fresh, collision-free muxed id."""

    invoice = Invoice(
        number=store.next_number(),
        muxed_id=new_muxed_id(store.used_muxed_ids()),
        amount=str(amount),
        asset=asset,
        client=client,
        description=description,
        due_date=due_date,
    )
    return store.add(invoice)
