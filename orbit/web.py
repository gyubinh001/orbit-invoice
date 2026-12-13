"""The dashboard: a read-mostly HTTP view over the invoice store.

Deliberately stdlib-only (``http.server``) so ``orbit serve`` works from a fresh
clone with no front-end toolchain.  The JSON API is the same data the CLI uses,
which keeps the two surfaces honest with each other.
"""

from __future__ import annotations

import json
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import keys, payments, receipts
from .config import Settings
from .invoices import Invoice, InvoiceStore, payment_uri
from .reconcile import reconcile_store

STATIC_DIR = Path(__file__).parent / "static"
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
}


def invoice_view(invoice: Invoice, merchant_public: str, settings: Settings) -> dict:
    return {
        **invoice.to_dict(),
        "payment_address": invoice.payment_address(merchant_public),
        "payment_uri": payment_uri(invoice, merchant_public),
        "overdue": invoice.is_overdue(),
        "explorer": settings.explorer_tx(invoice.payment["tx_hash"]) if invoice.payment else None,
    }


def summary_of(invoices: list[Invoice]) -> dict:
    outstanding = sum(
        (inv.amount_decimal for inv in invoices if inv.status == "pending"), Decimal(0)
    )
    settled = sum(
        (Decimal(inv.payment["paid_amount"]) for inv in invoices if inv.payment),
        Decimal(0),
    )
    return {
        "count": len(invoices),
        "pending": sum(1 for inv in invoices if inv.status == "pending"),
        "paid": sum(1 for inv in invoices if inv.status in ("paid", "overpaid")),
        "outstanding": str(outstanding),
        "settled": str(settled),
    }


def make_handler(settings: Settings) -> type[BaseHTTPRequestHandler]:
    store = InvoiceStore(settings.invoices_path)
    server = payments.server_for(settings)

    class Handler(BaseHTTPRequestHandler):
        server_version = "OrbitInvoice/1.0"

        # -- helpers -------------------------------------------------------
        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, payload: dict) -> None:
            self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _merchant(self) -> str | None:
            try:
                return keys.public_key(settings, "merchant")
            except keys.MissingKeyError:
                return None

        # -- routes --------------------------------------------------------
        def do_GET(self) -> None:  # noqa: N802 - http.server API
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                return self._static("index.html")
            if path.startswith("/static/"):
                return self._static(path[len("/static/") :])
            if path == "/api/health":
                return self._json(
                    200,
                    {
                        "ok": True,
                        "network": settings.network,
                        "horizon": settings.horizon_url,
                        "merchant": self._merchant(),
                    },
                )
            if path == "/api/invoices":
                merchant = self._merchant()
                invoices = store.all()
                return self._json(
                    200,
                    {
                        "network": settings.network,
                        "merchant": merchant,
                        "summary": summary_of(invoices),
                        "invoices": [invoice_view(inv, merchant, settings) for inv in invoices] if merchant else [],
                    },
                )
            if path.startswith("/api/invoices/"):
                return self._invoice_detail(unquote(path[len("/api/invoices/") :]))
            if path.startswith("/qr/") and path.endswith(".png"):
                return self._qr(unquote(path[len("/qr/") : -len(".png")]))
            return self._json(404, {"error": "not found", "path": path})

        def do_POST(self) -> None:  # noqa: N802 - http.server API
            path = urlparse(self.path).path
            merchant = self._merchant()
            if path == "/api/reconcile":
                if not merchant:
                    return self._json(400, {"error": "no merchant key; run `orbit init`"})
                try:
                    changes = reconcile_store(server, store, merchant)
                except Exception as exc:  # noqa: BLE001 - surface the network error to the UI
                    return self._json(502, {"error": f"{type(exc).__name__}: {exc}"})
                return self._json(200, {"changes": changes, "summary": summary_of(store.all())})
            return self._json(404, {"error": "not found", "path": path})

        # -- implementations ----------------------------------------------
        def _static(self, name: str) -> None:
            candidate = (STATIC_DIR / name).resolve()
            if not str(candidate).startswith(str(STATIC_DIR.resolve())) or not candidate.is_file():
                return self._json(404, {"error": "not found", "path": name})
            self._send(200, candidate.read_bytes(), CONTENT_TYPES.get(candidate.suffix, "application/octet-stream"))

        def _invoice_detail(self, number: str) -> None:
            merchant = self._merchant()
            try:
                invoice = store.get(number)
            except Exception:  # noqa: BLE001 - unknown invoice
                return self._json(404, {"error": f"no invoice {number}"})
            view = invoice_view(invoice, merchant, settings) if merchant else invoice.to_dict()
            receipt_path = settings.receipts_dir / f"{invoice.number}.receipt.json"
            if receipt_path.exists():
                view["receipt"] = receipts.load_receipt(receipt_path)
            return self._json(200, view)

        def _qr(self, number: str) -> None:
            merchant = self._merchant()
            if not merchant:
                return self._json(400, {"error": "no merchant key"})
            try:
                import qrcode
                from io import BytesIO

                invoice = store.get(number)
                image = qrcode.make(payment_uri(invoice, merchant))
                buffer = BytesIO()
                image.save(buffer, format="PNG")
                return self._send(200, buffer.getvalue(), "image/png")
            except ImportError:
                return self._json(501, {"error": "qrcode is not installed; pip install qrcode pillow"})
            except Exception as exc:  # noqa: BLE001
                return self._json(404, {"error": f"{type(exc).__name__}: {exc}"})

        def log_message(self, format: str, *args) -> None:  # noqa: A002 - stdlib signature
            print(f"[orbit] {self.address_string()} {format % args}")

    return Handler


def serve(settings: Settings, host: str = "127.0.0.1", port: int = 8765) -> None:
    handler = make_handler(settings)
    httpd = ThreadingHTTPServer((host, port), handler)
    print(f"Orbit Invoice dashboard — http://{host}:{port}  ({settings.network})")
    print(f"Invoice store: {settings.invoices_path}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        httpd.server_close()
