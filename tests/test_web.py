import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest
from stellar_sdk import Keypair

from orbit import keys
from orbit.invoices import InvoiceStore, create_invoice
from orbit.web import make_handler
from tests.conftest import account

ISSUER = account(1)
ASSET = f"TUSDC:{ISSUER}"


@pytest.fixture()
def dashboard(settings):
    keys.save(settings, "merchant", Keypair.random())
    create_invoice(InvoiceStore(settings.invoices_path), amount="250", asset=ASSET, client="Northwind")

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(settings))
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host, port = httpd.server_address
    yield f"http://{host}:{port}"
    httpd.shutdown()
    httpd.server_close()


def get(url, raw=False):
    with urllib.request.urlopen(url, timeout=10) as response:
        body = response.read()
        if raw:
            return response.status, body.decode("utf-8")
        return response.status, json.loads(body)


def test_index_serves_html(dashboard):
    status, body = get(dashboard + "/", raw=True)
    assert status == 200
    assert "Orbit Invoice" in body


def test_stylesheet_and_script(dashboard):
    for path, needle in (("/static/style.css", "--accent"), ("/static/app.js", "reconcile")):
        status, body = get(dashboard + path, raw=True)
        assert status == 200 and needle in body


def test_invoices_api(dashboard):
    status, payload = get(dashboard + "/api/invoices")
    assert status == 200
    assert payload["network"] == "testnet"
    assert payload["summary"]["pending"] == 1
    invoice = payload["invoices"][0]
    assert invoice["payment_address"].startswith("M")
    assert invoice["payment_uri"].startswith("web+stellar:pay?")


def test_invoice_detail_and_404(dashboard):
    _, payload = get(dashboard + "/api/invoices")
    number = payload["invoices"][0]["number"]
    status, detail = get(dashboard + f"/api/invoices/{number}")
    assert status == 200 and detail["number"] == number

    with pytest.raises(urllib.error.HTTPError) as excinfo:
        get(dashboard + "/api/invoices/INV-1999-0001")
    assert excinfo.value.code == 404


def test_qr_endpoint(dashboard):
    _, payload = get(dashboard + "/api/invoices")
    number = payload["invoices"][0]["number"]
    with urllib.request.urlopen(dashboard + f"/qr/{number}.png", timeout=10) as response:
        body = response.read()
    assert body[:8] == b"\x89PNG\r\n\x1a\n"


def test_health(dashboard):
    status, payload = get(dashboard + "/api/health")
    assert status == 200 and payload["ok"] is True
    assert payload["merchant"].startswith("G")
