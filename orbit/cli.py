"""Orbit Invoice command line.

    orbit init --role merchant          create + fund a merchant account
    orbit invoice create --amount 250 --asset TUSDC:G... --client "Acme"
    orbit invoice list                  every invoice and its status
    orbit quote INV-2026-0001 --with XLM
    orbit pay INV-2026-0001             pay from the demo client account
    orbit watch --once                  reconcile from Horizon
    orbit verify .orbit/receipts/INV-2026-0001.receipt.json
    orbit demo                          the whole flow on testnet, end to end
    orbit serve                         dashboard on http://127.0.0.1:8765
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from decimal import Decimal

from . import keys, payments, receipts, refunds
from .assets import parse_asset
from .config import Settings, load_settings
from .demo import run_demo
from .invoices import InvoiceError, InvoiceStore, create_invoice, payment_uri
from .quotes import NoPathError, QuoteDriftError, check_drift, quote_to_deliver
from .reconcile import reconcile_store


def _settings(args: argparse.Namespace) -> Settings:
    settings = load_settings(getattr(args, "network", None), getattr(args, "home", None))
    settings.ensure_dirs()
    return settings


def _store(settings: Settings) -> InvoiceStore:
    return InvoiceStore(settings.invoices_path)


def _merchant(settings: Settings, required: bool = True) -> str | None:
    try:
        return keys.public_key(settings, "merchant")
    except keys.MissingKeyError:
        if required:
            raise keys.MissingKeyError("no merchant key yet — run `orbit init --role merchant --fund`")
        return None


def _xlm_balance(server, account_id: str) -> str:
    account = server.load_account(account_id)
    for balance in (account.raw_data or {}).get("balances", []):
        if balance.get("asset_type") == "native":
            return str(balance.get("balance"))
    return "0"


def _print_table(rows: list[list[str]], headers: list[str]) -> None:
    widths = [max(len(str(row[i])) for row in [headers, *rows]) for i in range(len(headers))]
    line = "  ".join(str(head).ljust(width) for head, width in zip(headers, widths))
    print(line)
    print("  ".join("-" * width for width in widths))
    for row in rows:
        print("  ".join(str(cell).ljust(width) for cell, width in zip(row, widths)))


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------
def cmd_init(args: argparse.Namespace) -> int:
    settings = _settings(args)
    server = payments.server_for(settings)
    roles = [args.role] if args.role else ["merchant"]
    for role in roles:
        keypair = keys.load_or_create(settings, role)
        created = payments.ensure_funded(server, settings, keypair) if args.fund else False
        print(f"{role:<9} {keypair.public_key}  {'funded now' if created else 'exists'}")
        if args.fund and not created:
            print(f"          balance: {_xlm_balance(server, keypair.public_key)} XLM")
    print(f"\nnetwork: {settings.network}   home: {settings.home}")
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    settings = _settings(args)
    run = run_demo(settings, amount=args.amount, asset_code=args.asset_code)
    return 0 if run.evidence.get("ok") else 1


def cmd_invoice_create(args: argparse.Namespace) -> int:
    settings = _settings(args)
    merchant = _merchant(settings)
    store = _store(settings)
    try:
        invoice = create_invoice(
            store,
            amount=args.amount,
            asset=args.asset,
            client=args.client or "",
            description=args.description or "",
            due_date=args.due,
        )
    except InvoiceError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"{invoice.number}  {invoice.amount} {invoice.asset}")
    print(f"pay to      {invoice.payment_address(merchant)}")
    print(f"memo        {invoice.memo()}")
    print(f"uri         {payment_uri(invoice, merchant)}")
    return 0


def cmd_invoice_list(args: argparse.Namespace) -> int:
    settings = _settings(args)
    store = _store(settings)
    invoices = store.all()
    if not invoices:
        print("no invoices yet")
        return 0
    rows = [
        [
            invoice.number,
            invoice.client or "—",
            f"{invoice.amount} {invoice.asset.split(':')[0]}",
            ("overdue/" if invoice.is_overdue() else "") + invoice.status,
            (invoice.payment or {}).get("tx_hash", "")[:12],
        ]
        for invoice in invoices
    ]
    _print_table(rows, ["INVOICE", "CLIENT", "AMOUNT", "STATUS", "TX"])
    open_amount = sum((inv.amount_decimal for inv in invoices if inv.is_open), Decimal(0))
    print(f"\n{sum(1 for i in invoices if i.is_open)} open · {open_amount} outstanding")
    return 0


def cmd_invoice_show(args: argparse.Namespace) -> int:
    settings = _settings(args)
    merchant = _merchant(settings)
    try:
        invoice = _store(settings).get(args.number)
    except InvoiceError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    payload = {
        **invoice.to_dict(),
        "payment_address": invoice.payment_address(merchant),
        "payment_uri": payment_uri(invoice, merchant),
        "explorer": settings.explorer_tx(invoice.payment["tx_hash"]) if invoice.payment else None,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def cmd_quote(args: argparse.Namespace) -> int:
    settings = _settings(args)
    server = payments.server_for(settings)
    store = _store(settings)
    try:
        invoice = store.get(args.number)
    except InvoiceError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    try:
        quote = quote_to_deliver(server, invoice.asset, invoice.amount, send_asset=args.with_asset)
    except NoPathError as exc:
        print(f"no route: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(quote.as_dict(), indent=2))
    return 0


def cmd_pay(args: argparse.Namespace) -> int:
    """Payer side: quote, guard against drift, then submit a strict-send path payment."""

    settings = _settings(args)
    server = payments.server_for(settings)
    merchant = _merchant(settings)
    store = _store(settings)
    try:
        invoice = store.get(args.number)
    except InvoiceError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not invoice.is_open:
        print(f"{invoice.number} is already {invoice.status}")
        return 0

    client = keys.load(settings, args.role)
    payments.ensure_funded(server, settings, client)

    previous = invoice.quote or None
    quote = quote_to_deliver(server, invoice.asset, invoice.amount, send_asset=args.with_asset)
    if previous:
        from .quotes import Quote

        try:
            check_drift(Quote(**{**previous, "send_amount": Decimal(previous["send_amount"]), "destination_amount": Decimal(previous["destination_amount"]), "path": tuple(previous["path"])}), quote)
        except QuoteDriftError as exc:
            print(f"stale quote: {exc}", file=sys.stderr)
            return 3
    print(f"pay {quote.send_max} {quote.send_asset} (expected {quote.send_amount}) to deliver {invoice.amount} {invoice.asset}")
    if args.dry_run:
        print("dry run — not submitting")
        return 0

    result = payments.path_payment_exact_delivery(
        server,
        settings,
        client,
        destination=invoice.payment_address(merchant),
        send_asset=quote.send_asset,
        send_max=quote.send_max,
        destination_asset=invoice.asset,
        destination_amount=invoice.amount,
        path=list(quote.path),
        memo=invoice.memo(),
    )
    print(f"submitted {result.hash} (ledger {result.ledger})")
    print(settings.explorer_tx(result.hash))
    changes = reconcile_store(server, store, merchant)
    for change in changes:
        print(f"reconciled {change['number']} -> {change['status']}")
    return 0


def cmd_refund(args: argparse.Namespace) -> int:
    """Merchant side: return an overpayment as a claimable balance."""

    settings = _settings(args)
    server = payments.server_for(settings)
    store = _store(settings)
    merchant = keys.load(settings, "merchant")
    try:
        invoice = store.get(args.number)
        refund = refunds.create_refund(server, settings, merchant, invoice, memo=invoice.memo())
    except (InvoiceError, refunds.RefundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    store.update(invoice)
    print(f"refunded {refund['amount']} {invoice.asset.split(':')[0]} to {refund['claimant']}")
    print(f"balance  {refund['balance_id']}")
    print(f"tx       {settings.explorer_tx(refund['tx_hash'])}")
    return 0


def cmd_claim(args: argparse.Namespace) -> int:
    """Payer side: claim the refund left on an invoice."""

    settings = _settings(args)
    server = payments.server_for(settings)
    store = _store(settings)
    keypair = keys.load(settings, args.role)
    try:
        invoice = store.get(args.number)
        result = refunds.claim_refund(server, settings, keypair, invoice)
    except (InvoiceError, refunds.RefundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    invoice.payment["refund"]["claimed_tx"] = result.hash
    store.update(invoice)
    print(f"claimed {invoice.payment['refund']['amount']} — {settings.explorer_tx(result.hash)}")
    return 0


def cmd_watch(args: argparse.Namespace) -> int:
    settings = _settings(args)
    server = payments.server_for(settings)
    merchant = _merchant(settings)
    store = _store(settings)
    while True:
        changes = reconcile_store(server, store, merchant)
        stamp = time.strftime("%H:%M:%S")
        if changes:
            for change in changes:
                print(f"{stamp}  {change['number']} -> {change['status']}  {change['tx_hash']}")
        elif args.verbose:
            print(f"{stamp}  no new payments")
        if args.once:
            return 0
        time.sleep(args.interval)


def cmd_verify(args: argparse.Namespace) -> int:
    settings = _settings(args)
    server = payments.server_for(settings)
    receipt = receipts.load_receipt(args.receipt)
    result = receipts.verify_receipt(server, receipt)
    for check in result["checks"]:
        print(f"{'✓' if check['ok'] else '✗'} {check['name']:<12} {check['detail']}")
    print("\nVERIFIED" if result["ok"] else "\nNOT VERIFIED")
    return 0 if result["ok"] else 1


def cmd_status(args: argparse.Namespace) -> int:
    settings = _settings(args)
    merchant = _merchant(settings, required=False)
    invoices = _store(settings).all()
    print(f"network   {settings.network}")
    print(f"merchant  {merchant or '—'}")
    print(f"invoices  {len(invoices)} ({sum(1 for i in invoices if i.is_open)} open)")
    print(f"home      {settings.home}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from .web import serve

    settings = _settings(args)
    serve(settings, host=args.host, port=args.port)
    return 0


# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="orbit", description="Orbit Invoice — invoice in one asset, settle on Stellar")
    parser.add_argument("--network", choices=["testnet", "mainnet"], help="Stellar network (default: testnet)")
    parser.add_argument("--home", help="state directory (default: ./.orbit)")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="create (and optionally fund) a role's keypair")
    init.add_argument("--role", choices=list(keys.ROLES), default="merchant")
    init.add_argument("--fund", action="store_true", help="fund through Friendbot on testnet")
    init.set_defaults(func=cmd_init)

    demo = sub.add_parser("demo", help="run the full flow on testnet")
    demo.add_argument("--amount", default="250")
    demo.add_argument("--asset-code", default="TUSDC")
    demo.set_defaults(func=cmd_demo)

    invoice = sub.add_parser("invoice", help="create, list or show invoices")
    invoice_sub = invoice.add_subparsers(dest="invoice_command", required=True)

    create = invoice_sub.add_parser("create")
    create.add_argument("--amount", required=True)
    create.add_argument("--asset", required=True, help="XLM or CODE:ISSUER")
    create.add_argument("--client", default="")
    create.add_argument("--description", default="")
    create.add_argument("--due", default=None, help="YYYY-MM-DD")
    create.set_defaults(func=cmd_invoice_create)

    listing = invoice_sub.add_parser("list")
    listing.set_defaults(func=cmd_invoice_list)

    show = invoice_sub.add_parser("show")
    show.add_argument("number")
    show.set_defaults(func=cmd_invoice_show)

    quote = sub.add_parser("quote", help="price a route to pay an invoice")
    quote.add_argument("number")
    quote.add_argument("--with", dest="with_asset", default="XLM", help="asset the payer holds")
    quote.set_defaults(func=cmd_quote)

    pay = sub.add_parser("pay", help="pay an invoice from a local role (demo payer)")
    pay.add_argument("number")
    pay.add_argument("--with", dest="with_asset", default="XLM")
    pay.add_argument("--role", default="client", choices=list(keys.ROLES))
    pay.add_argument("--dry-run", action="store_true")
    pay.set_defaults(func=cmd_pay)

    refund = sub.add_parser("refund", help="return an overpayment as a claimable balance")
    refund.add_argument("number")
    refund.set_defaults(func=cmd_refund)

    claim = sub.add_parser("claim", help="claim a refund left on an invoice (payer side)")
    claim.add_argument("number")
    claim.add_argument("--role", default="client", choices=list(keys.ROLES))
    claim.set_defaults(func=cmd_claim)

    watch = sub.add_parser("watch", help="reconcile payments from Horizon")
    watch.add_argument("--once", action="store_true")
    watch.add_argument("--interval", type=int, default=15)
    watch.add_argument("--verbose", action="store_true")
    watch.set_defaults(func=cmd_watch)

    verify = sub.add_parser("verify", help="verify a receipt file against the chain")
    verify.add_argument("receipt")
    verify.set_defaults(func=cmd_verify)

    status = sub.add_parser("status", help="show store and network state")
    status.set_defaults(func=cmd_status)

    serve = sub.add_parser("serve", help="run the dashboard")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.set_defaults(func=cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except keys.MissingKeyError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except payments.NetworkError as exc:
        print(f"network error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
