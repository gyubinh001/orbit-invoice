# Orbit Invoice

<img src="docs/logo.png" width="96" alt="Orbit Invoice logo" align="right" />

**Invoice in the asset you think in. Get paid in the asset your client holds. Settle on Stellar.**

Orbit Invoice is an invoicing tool for freelancers and small studios that work with
clients abroad. You issue an invoice in a stablecoin; your client pays with whatever
they hold — USDC, EURC, or plain XLM. Stellar's own order books convert the payment
atomically, each invoice gets its own on-chain payment address, and the merchant gets a
receipt anyone can verify against the chain.

Built for **Stellar Hacks: Full Orbit** (2026), on Stellar testnet.

<!-- EVIDENCE:START -->

Network **testnet** · run at `2026-12-13T03:58:09Z` · `orbit demo --amount 250`

| Role | Account |
| --- | --- |
| issuer | [`GBSL5CDZHMGE4GOMV3CQMWLDL56JSWWZQ2K3HKUV7FHFJ25Y5TJFH52Q`](https://stellar.expert/explorer/testnet/account/GBSL5CDZHMGE4GOMV3CQMWLDL56JSWWZQ2K3HKUV7FHFJ25Y5TJFH52Q) |
| merchant | [`GCPGSZJJUEW2XWMQFRCBJA4WHDERCW2KYOCDLSTSZM5BJPGVRODHPUMW`](https://stellar.expert/explorer/testnet/account/GCPGSZJJUEW2XWMQFRCBJA4WHDERCW2KYOCDLSTSZM5BJPGVRODHPUMW) |
| client | [`GCDIN45LBQHOGXATH7J4HGBWTC73Q6VRFZYBH7YQJVAX3BZ6ZPRZQH64`](https://stellar.expert/explorer/testnet/account/GCDIN45LBQHOGXATH7J4HGBWTC73Q6VRFZYBH7YQJVAX3BZ6ZPRZQH64) |

| Step | Transaction |
| --- | --- |
| merchant trustline | [`cf9b49bb503058b2…`](https://stellar.expert/explorer/testnet/tx/cf9b49bb503058b2e20b39f8be6330bac3f534c899bcdb83aeb388e6741d285e) |
| dex offer | [`6e105c7e9273d8c3…`](https://stellar.expert/explorer/testnet/tx/6e105c7e9273d8c3d9b9fd992fab796e668cabc62fb45c837d7f9b8fcb079c17) |
| path payment submitted | [`da936be3fd893b65…`](https://stellar.expert/explorer/testnet/tx/da936be3fd893b65f4dc366bdf4910e65bda8557e19d6885f09a0dbbc12e442d) |
| client trustline | [`ffa466d1cf49d03d…`](https://stellar.expert/explorer/testnet/tx/ffa466d1cf49d03dc7d8607a615d504224ff3d775b3143da5c504053e6f3e81f) |
| client funded with the invoice asset | [`d71927423eb5445d…`](https://stellar.expert/explorer/testnet/tx/d71927423eb5445db02bd82f7883d5512f75f46f743f2f2cfb19fd3142f84c7e) |
| direct payment submitted | [`68849d3c55116a44…`](https://stellar.expert/explorer/testnet/tx/68849d3c55116a448a5d428fc75bbf534ff92b8b845eebd7a4ad54ca7d5e3633) |
| reconciled INV-2026-0001 | [`da936be3fd893b65…`](https://stellar.expert/explorer/testnet/tx/da936be3fd893b65f4dc366bdf4910e65bda8557e19d6885f09a0dbbc12e442d) |
| reconciled INV-2026-0002 | [`68849d3c55116a44…`](https://stellar.expert/explorer/testnet/tx/68849d3c55116a448a5d428fc75bbf534ff92b8b845eebd7a4ad54ca7d5e3633) |

### Settlements

| Invoice | Amount | Status | Transaction |
| --- | --- | --- | --- |
| INV-2026-0001 | 250.0000000 TUSDC | paid | [`da936be3fd893b65…`](https://stellar.expert/explorer/testnet/tx/da936be3fd893b65f4dc366bdf4910e65bda8557e19d6885f09a0dbbc12e442d) |
| INV-2026-0002 | 40.0000000 TUSDC | paid | [`68849d3c55116a44…`](https://stellar.expert/explorer/testnet/tx/68849d3c55116a448a5d428fc75bbf534ff92b8b845eebd7a4ad54ca7d5e3633) |

Receipt `.orbit/receipts/INV-2026-0001.receipt.json` — checksum `70c1a87e28df4111829a1474…`, `orbit verify` → VERIFIED (checksum ✓, transaction ✓, ledger ✓, memo ✓, destination ✓, amount ✓).

<!-- EVIDENCE:END -->

---

## The problem it solves

A Korean design studio invoices a US client for $250. Today that means one of:

- a **bank wire** — $25–45 in fees, 2–5 business days, and the client has to know the
  studio's SWIFT details;
- a **payment link from a card processor** — 3–4 % plus FX spread, and the studio
  carries the reversal risk;
- **"just send me crypto"** — the client holds XLM, the invoice is in USDC, and now the
  two of them are negotiating a rate in a chat window at 11 pm.

Crypto invoicing tools exist, but most assume the payer holds the invoice asset, or they
put the invoice reference in a **memo** — which the payer can forget, wallets display
inconsistently, and nothing enforces. Reconciliation then becomes a human staring at a
block explorer.

Orbit Invoice fixes both ends:

| Problem | What this project does |
| --- | --- |
| Payer holds a different asset than the invoice | A **strict-receive path payment**: deliver *exactly* the invoice amount, spend at most a quoted maximum. The quote comes from Horizon's own strict-receive paths, so the price the payer sees is the price the chain executes. |
| Matching payments to invoices | **One muxed address (SEP-23) per invoice**. `to_muxed_id` on the payment record identifies the invoice; a memo is attached for humans, but nothing depends on it. |
| "Did this invoice really get paid?" | A **receipt**: a JSON document with a SHA-256 checksum over the invoice and settlement, plus a transaction hash. `orbit verify` re-checks the checksum *and* re-reads the transaction from Horizon. |
| Stale quotes | The dashboard stores the quote it showed the payer; a refreshed quote that moved more than 150 bps is refused instead of silently re-priced. |

## What actually runs

Everything below is exercised by the test suite (79 tests) and by the
`orbit demo` run whose transactions are listed at the top of this README.

| Capability | Status |
| --- | --- |
| Create invoices with a unique muxed payment address | working |
| SEP-0007 `web+stellar:pay` payment URI + QR code | working |
| Order-book quote via Horizon strict-receive paths, with slippage cap | working |
| Strict-receive path payment that delivers the exact invoice amount | working |
| Direct payment when the payer already holds the invoice asset | working |
| Reconciliation from Horizon, including partial / wrong-asset / failed-tx rejection | working |
| Overpayment detection (`paid` vs `overpaid`) | working |
| Signed receipt + `orbit verify` against Horizon | working |
| Web dashboard (stdlib HTTP server, no build step) | working |
| Mainnet | configurable (`--network mainnet`); the demo only ever runs on testnet |

Nothing is mocked in the evidence section: every hash there comes from an envelope
signed by a local keypair and submitted to `https://horizon-testnet.stellar.org`.

### Deliberately not built

- **No custody and no keys on a server.** The merchant key never leaves the machine
  running `orbit`; there is no hosted service in this repository.
- **No FX feed.** The app does not import a price API; paths come from Stellar's DEX.
  If the asset has no market, the tool says so instead of inventing a number.
- **No claimable balances / refunds yet** (see *Next*).
- **Soroban contracts are not used.** Everything here is classic Stellar operations —
  which is exactly why a judge can reproduce it with one command.

## How it works

```
  merchant                                    client
  ────────                                    ──────
  orbit invoice create
      │  number INV-2026-0001
      │  muxed address  M… (G… + 64-bit id)   ──►  invoice page / QR / SEP-0007 URI
      │  amount 250 TUSDC
      │
      │                                     orbit quote  ── Horizon /paths/strict-receive
      │                                          │           "cheapest route that delivers 250 TUSDC"
      │                                          ▼
      │                                     quote: 30.2 XLM (max 30.5 with 1 % slippage)
      │                                          │
      │  ◄──── path_payment_strict_receive ──────┘   deliver exactly 250 TUSDC to M…,
      │        send_max 30.5 XLM, memo INV-2026-0001   spend at most 30.5 XLM, atomic
      │
  orbit watch / dashboard "Check the chain"
      │  Horizon payments where to_muxed_id == 1…, asset == TUSDC, amount >= 250
      ▼
  invoice paid ──► receipt.json (checksum + tx hash) ──► orbit verify  (anyone, any time)
```

Three design choices carry the product:

1. **Muxed accounts instead of memos.** A `G…` account plus a 64-bit id encodes into an
   `M…` address. Payments to it land in one account, and Horizon reports `to_muxed_id`,
   so a merchant with 10 000 invoices still needs one account and zero memo handling.
   Memos remain for humans — the receipt check treats a missing memo as a warning, not a
   failure, because the *address* is what was paid.
2. **Strict-receive, not strict-send.** An invoice fixes the amount that must arrive. If
   the market improves between quote and submission, the payer spends less — they don't
   over-deliver and the merchant doesn't have to issue a partial refund. `send_max` is the
   quote plus a 1 % cap, signed by the payer.
3. **Receipts that verify themselves.** The receipt is a plain JSON document; `orbit
   verify` recomputes the SHA-256 checksum over its canonical form and then asks Horizon
   for the transaction, the payment destination, the asset and the amount. A receipt that
   has been edited fails the checksum; a receipt that points at a transaction that never
   happened fails the transaction check.

## How to run

Requirements: Python 3.11+, internet access to Horizon (public testnet).

```bash
git clone https://github.com/gyubinh001/orbit-invoice.git
cd orbit-invoice
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

# 1) the whole flow on testnet, in one command (~20 s)
python3 -m orbit demo

# 2) the dashboard, showing the invoices that demo created
python3 -m orbit serve        # http://127.0.0.1:8765
```

`orbit demo` creates three throwaway accounts through Friendbot, issues a demo asset,
posts the liquidity a path payment needs, issues two invoices, pays them (one in XLM via
the DEX, one in the invoice asset directly), reconciles from Horizon and verifies a
receipt. It writes `.orbit/demo-evidence.json` and exits non-zero if any step fails.

### Everyday usage

```bash
export ORBIT_NETWORK=testnet          # default
orbit init --role merchant --fund     # create + fund the merchant account
orbit invoice create --amount 250 --asset USDC:GA5Z… --client "Northwind"
#   INV-2026-0001  250.0000000 USDC:GA5Z…
#   pay to      M…
#   memo        INV-2026-0001
#   uri         web+stellar:pay?destination=M…&amount=250&asset_code=USDC…

orbit invoice list                    # table with status, overdue flag, tx
orbit quote INV-2026-0001 --with XLM  # what the payer would spend right now
orbit pay   INV-2026-0001 --with XLM  # payer side (demo client account)
orbit watch --once                    # reconcile; prints settled invoices
orbit verify .orbit/receipts/INV-2026-0001.receipt.json
orbit serve                           # dashboard
```

Configuration is environment-first:

| Variable | Meaning |
| --- | --- |
| `ORBIT_NETWORK` | `testnet` (default) or `mainnet` |
| `ORBIT_HOME` | state directory (default `./.orbit`) |
| `ORBIT_MERCHANT` | merchant secret seed, if you do not want it on disk |
| `ORBIT_HORIZON` | override the Horizon URL |

## The dashboard

`orbit serve` starts a stdlib-only HTTP server with a JSON API:

| Route | Purpose |
| --- | --- |
| `GET /` | dashboard (invoice table, outstanding/settled totals) |
| `GET /api/invoices` | the store as JSON, incl. payment URI and explorer link |
| `GET /api/invoices/{number}` | one invoice, plus its receipt if issued |
| `GET /qr/{number}.png` | QR code for the SEP-0007 payment URI |
| `POST /api/reconcile` | the "Check the chain" button — runs reconciliation |
| `GET /api/health` | network, Horizon endpoint, merchant address |

## Tests

```bash
python3 -m pytest -q     # 79 passed
```

The suite is offline by design: Horizon is replaced with a scripted fake that mirrors the
call chain the app uses (`strict_receive_paths`, `payments().for_account()`,
`transactions().transaction()`), so the tests also pin the *shape* of the network access.
Covered: asset parsing and amount validation, muxed address round-trips, invoice numbering
and store durability (UTF-8, atomic writes), quote selection and drift guard, reconciliation
(wrong asset, partial payment, failed transaction, already-claimed hash, overpayment),
receipt checksum tampering, ledger/memo/destination/amount verification failures, CLI
lifecycle, and the HTTP API.

## Limitations (stated plainly)

- **Testnet only in the demo.** The code path supports mainnet, but this repository has
  never moved real money; there is no audit, and the merchant key handling (file with
  `0600`, or `ORBIT_MERCHANT`) is appropriate for a single-operator tool, not a service.
- **Single-operator store.** `invoices.json` is a local file with atomic writes; it is
  not safe for several writers behind a network filesystem.
- **No refunds or disputes.** A wrong-amount payment below the invoice stays "pending"
  forever until someone acts; there is no claimable-balance flow yet.
- **USD/KRW conversion is out of scope.** The invoice is denominated in a Stellar asset;
  local-currency pricing needs an oracle the project deliberately does not fake.

## Next

1. **Claimable-balance refunds** for partial/over payments, with an expiry so a stuck
   invoice resolves itself.
2. **Multisig merchant accounts** (`med_threshold`) so a studio's accountant co-signs
   receipts above a threshold.
3. **A `web+stellar:` deep-link page** hosted as a static site, so the QR opens a wallet
   directly on a phone.
4. **Contract-based escrow** on Soroban for retainers, using the same muxed-address
   reconciliation model.

## Repository layout

```
orbit/
  config.py      network + storage settings (env-first)
  keys.py        role keypairs, 0600 files, ORBIT_MERCHANT override
  assets.py      "XLM" / "CODE:ISSUER" parsing, amount validation
  muxed.py       SEP-23 encode/decode
  invoices.py    invoice model, atomic JSON store, SEP-0007 URI
  quotes.py      Horizon path quotes, slippage cap, drift guard
  payments.py    funding, trustlines, payments, path payments, offers
  reconcile.py   payment matching (muxed id + asset + amount)
  receipts.py    receipt build/verify (checksum + chain re-read)
  demo.py        one-command end-to-end testnet run
  web.py         stdlib dashboard + JSON API
  cli.py         orbit <command>
  static/        dashboard HTML/CSS/JS
tests/           79 offline tests + Horizon fake
scripts/         update_evidence.py (regenerates the table above)
docs/            architecture.md, demo-script.md, submission.md
AGENTS.md        how to run this repo without reading the CLI help
LICENSE          MIT
```

## Licence

MIT — see [LICENSE](LICENSE).
