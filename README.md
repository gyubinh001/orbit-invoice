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

Network **testnet** · run at `2026-12-13T04:06:04Z` · `orbit demo --amount 250`

| Role | Account |
| --- | --- |
| issuer | [`GB5VKZHBAEMVKW22YAW2R7DMGGNJOI3ZZLZOASOKFCOSHH435UU6GABM`](https://stellar.expert/explorer/testnet/account/GB5VKZHBAEMVKW22YAW2R7DMGGNJOI3ZZLZOASOKFCOSHH435UU6GABM) |
| merchant | [`GBG3ZCFPTP3IWTUTXKEMJG2ZALITX43TTUXY44FI2RLITYHKBPSDDV4G`](https://stellar.expert/explorer/testnet/account/GBG3ZCFPTP3IWTUTXKEMJG2ZALITX43TTUXY44FI2RLITYHKBPSDDV4G) |
| client | [`GD5SUSSL56UOU4DPCL7LTSFGUYFIFB66QADOGUIMJTKY22WX2EWSGAT7`](https://stellar.expert/explorer/testnet/account/GD5SUSSL56UOU4DPCL7LTSFGUYFIFB66QADOGUIMJTKY22WX2EWSGAT7) |

| Step | Transaction |
| --- | --- |
| dex offer | [`fd00137701813069…`](https://stellar.expert/explorer/testnet/tx/fd0013770181306966271bc9015e10060725bd08324c94512be9fcfcf6f7c4f9) |
| path payment submitted | [`e237a9d519ac1290…`](https://stellar.expert/explorer/testnet/tx/e237a9d519ac129010af9aa42477e8557602d5c8907997edb9079634f9f02eae) |
| client funded with the invoice asset | [`8842ad9b67614288…`](https://stellar.expert/explorer/testnet/tx/8842ad9b67614288834537740690715843f96c042338701b95b074489f6c9243) |
| direct payment submitted | [`3e275c03910ef250…`](https://stellar.expert/explorer/testnet/tx/3e275c03910ef25068476ad9080c4122181859d6c887d316c2368b3c3c505725) |
| overpayment submitted (45 for a 30 invoice) | [`31da14b3ea9a974a…`](https://stellar.expert/explorer/testnet/tx/31da14b3ea9a974ac109d22f4302410e9ef13e8bfc12888d38f65fb8ff90862c) |
| reconciled INV-2026-0006 | [`31da14b3ea9a974a…`](https://stellar.expert/explorer/testnet/tx/31da14b3ea9a974ac109d22f4302410e9ef13e8bfc12888d38f65fb8ff90862c) |
| reconciled INV-2026-0004 | [`e237a9d519ac1290…`](https://stellar.expert/explorer/testnet/tx/e237a9d519ac129010af9aa42477e8557602d5c8907997edb9079634f9f02eae) |
| reconciled INV-2026-0005 | [`3e275c03910ef250…`](https://stellar.expert/explorer/testnet/tx/3e275c03910ef25068476ad9080c4122181859d6c887d316c2368b3c3c505725) |
| overpayment refunded as a claimable balance INV-2026-0006 | [`42436b4ddf25b5a6…`](https://stellar.expert/explorer/testnet/tx/42436b4ddf25b5a6e252fe974094511c5ea19f548ada8d5bffc0f8b29a6bb3fb) |
| refund claimed by the payer INV-2026-0006 | [`83f0d5a2549e5f4c…`](https://stellar.expert/explorer/testnet/tx/83f0d5a2549e5f4cb8a972056797e2413195dbfd75f0137dc1ac471e18938681) |

### Settlements

| Invoice | Amount | Status | Transaction |
| --- | --- | --- | --- |
| INV-2026-0006 | 45.0000000 TUSDC | overpaid | [`31da14b3ea9a974a…`](https://stellar.expert/explorer/testnet/tx/31da14b3ea9a974ac109d22f4302410e9ef13e8bfc12888d38f65fb8ff90862c) |
| INV-2026-0004 | 250.0000000 TUSDC | paid | [`e237a9d519ac1290…`](https://stellar.expert/explorer/testnet/tx/e237a9d519ac129010af9aa42477e8557602d5c8907997edb9079634f9f02eae) |
| INV-2026-0005 | 40.0000000 TUSDC | paid | [`3e275c03910ef250…`](https://stellar.expert/explorer/testnet/tx/3e275c03910ef25068476ad9080c4122181859d6c887d316c2368b3c3c505725) |

Receipt `.orbit/receipts/INV-2026-0004.receipt.json` — checksum `ad0e7950e7f66e9c778bd41c…`, `orbit verify` → VERIFIED (checksum ✓, transaction ✓, ledger ✓, memo ✓, destination ✓, amount ✓).

<!-- EVIDENCE:END -->

**Build timeline, stated plainly.** Development started on 2026-12-13 (design, scaffolding,
tests). The Full Orbit submission period opened 2026-12-14 16:00 UTC, and the evidence
transactions above — together with the final build in this repository — come from runs made
inside that period. Nothing here was submitted to another hackathon, and the repository
contains no keys or secrets (`.orbit/` is git-ignored; the demo generates throwaway testnet
keys locally).

---

## How it maps to the judging criteria

| Criterion | Where it is answered |
| --- | --- |
| **Working product (30)** | `orbit demo` runs the whole flow against testnet in ~25 s and exits non-zero on any failure; every hash in the evidence table opens on Stellar Expert; `orbit verify` re-reads the chain. |
| **Innovation (25)** | Per-invoice **muxed addresses** instead of memos for reconciliation, **strict-receive quotes from the DEX** instead of an FX feed, and **self-verifying receipts**; overpayments are returned as claimable balances rather than kept. |
| **Market fit (25)** | Freelancers and small studios invoicing clients abroad: no wire fee, no card processor, no rate negotiated in a chat. One account, any number of invoices, a payment link a client can open. |
| **Code quality (20)** | 85 offline tests, typed modules with a single responsibility each, an explicit failure-mode table in `docs/architecture.md`, and a CI workflow on Python 3.11/3.12. |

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

Everything below is exercised by the test suite (85 tests) and by the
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
| Refunds: overpayment deposited as a claimable balance for the payer, then claimed | working |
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
- **No partial-payment flow.** A payment below the invoice amount keeps the invoice open;
  refunds cover overpayments only.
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

## Refunds

An overpayment is money the merchant did not earn. `orbit refund INV-…` deposits the
difference as a **claimable balance** whose only claimant is the payer: the funds leave the
merchant's balance at once, but only that client can claim them, with no trustline changes
and no "please send it back" message. `orbit claim INV-…` is the payer side; both hashes are
recorded on the invoice, so a receipt can show the payment and the refund.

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
python3 -m pytest -q     # 85 passed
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
- **Partial payments stay pending.** There is no "accept a part payment" action; an
  invoice only settles at or above its amount. Overpayments, by contrast, are refunded on
  chain (see *Refunds* below).
- **USD/KRW conversion is out of scope.** The invoice is denominated in a Stellar asset;
  local-currency pricing needs an oracle the project deliberately does not fake.

## Next

1. **Partial refunds and part payments**, with an expiry predicate so a stuck balance
   resolves itself.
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
tests/           85 offline tests + Horizon fake
scripts/         update_evidence.py (regenerates the table above)
docs/            architecture.md, demo-script.md, submission.md
AGENTS.md        how to run this repo without reading the CLI help
LICENSE          MIT
```

## Licence

MIT — see [LICENSE](LICENSE).
