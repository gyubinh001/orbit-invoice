import json

from orbit import keys
from orbit.cli import main
from tests.conftest import account

ISSUER = account(1)
ASSET = f"TUSDC:{ISSUER}"


def run(capsys, *args):
    code = main(list(args))
    return code, capsys.readouterr().out


def test_init_creates_key_without_network(settings, capsys):
    code, out = run(capsys, "--home", str(settings.home), "init", "--role", "merchant")
    assert code == 0
    assert keys.public_key(settings, "merchant") in out


def test_invoice_lifecycle_through_cli(settings, capsys):
    main(["--home", str(settings.home), "init", "--role", "merchant"])
    capsys.readouterr()

    code, out = run(
        capsys,
        "--home",
        str(settings.home),
        "invoice",
        "create",
        "--amount",
        "250",
        "--asset",
        ASSET,
        "--client",
        "Northwind",
        "--description",
        "Brand sprint",
    )
    assert code == 0
    assert "INV-" in out and "web+stellar:pay?" in out
    number = out.split()[0]

    code, out = run(capsys, "--home", str(settings.home), "invoice", "list")
    assert code == 0
    assert number in out and "pending" in out

    code, out = run(capsys, "--home", str(settings.home), "invoice", "show", number)
    payload = json.loads(out)
    assert payload["number"] == number
    assert payload["payment_address"].startswith("M")
    assert payload["payment_uri"].startswith("web+stellar:pay?")

    code, out = run(capsys, "--home", str(settings.home), "status")
    assert code == 0 and "1 (1 open)" in out


def test_invoice_create_rejects_bad_amount(settings, capsys):
    main(["--home", str(settings.home), "init", "--role", "merchant"])
    code = main(
        ["--home", str(settings.home), "invoice", "create", "--amount", "0", "--asset", ASSET]
    )
    assert code == 2


def test_missing_merchant_is_a_clear_error(settings, capsys):
    code = main(["--home", str(settings.home), "invoice", "create", "--amount", "1", "--asset", ASSET])
    assert code != 0
    assert "merchant" in capsys.readouterr().err


def test_unknown_invoice_exits_nonzero(settings, capsys):
    main(["--home", str(settings.home), "init", "--role", "merchant"])
    code = main(["--home", str(settings.home), "invoice", "show", "INV-1999-0001"])
    assert code == 2
