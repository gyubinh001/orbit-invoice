# DoraHacks submission — Orbit Invoice

Ready-to-paste text for the BUIDL page of **Stellar Hacks: Full Orbit**
(submissions 2026-12-14 16:00 UTC → 2026-12-29 20:00 UTC, prize pool $10,000 paid in XLM
to the top ten).

---

## Project name

Orbit Invoice

## Tagline (one line)

Invoice in the asset you think in, get paid in the asset your client holds — and get a
receipt anyone can verify on Stellar.

## Repository

https://github.com/gyubinh001/orbit-invoice (MIT)

## What it does

Orbit Invoice is a small, self-hosted invoicing tool for freelancers and studios with
clients abroad. The merchant issues an invoice denominated in any Stellar asset. The
client pays with whatever they hold — USDC, EURC, or plain XLM. The payment is a
**strict-receive path payment**, so the chain converts it atomically and delivers exactly
the invoiced amount, never more and never less, while a signed `send_max` caps what the
payer can spend.

Three pieces make the reconciliation work:

1. **One muxed address (SEP-23) per invoice.** The invoice id is packed into the payment
   address, so Horizon reports `to_muxed_id` on the payment. A merchant needs one account
   for unlimited invoices, and no payment depends on the payer remembering a memo.
2. **Quotes from Stellar's own order books.** The app asks Horizon for strict-receive
   paths rather than calling an FX API, so the price shown is the price the chain
   executes. A slippage cap (1 %) covers submission latency; a drift guard (150 bps)
   refuses a stale quote rather than silently re-pricing the invoice.
3. **Receipts that verify themselves.** A paid invoice produces a JSON receipt with a
   SHA-256 checksum over the invoice and settlement. `orbit verify` recomputes the
   checksum and re-reads the transaction, ledger, memo, destination, asset and amount
   from Horizon — a receipt cannot be edited, and cannot reference a payment that never
   happened.

Overpayments are not kept by accident: `orbit refund` deposits the difference as a
**claimable balance** whose only claimant is the payer, and `orbit claim` is the payer's
side — both transaction hashes are recorded on the invoice.

It also runs a dashboard (`orbit serve`, stdlib HTTP server, no build step) with a
JSON API, a per-invoice QR code of the SEP-0007 `web+stellar:pay` URI, and a
"Check the chain" button that runs reconciliation.

## Who it is for

Solo designers, developers, translators and small studios invoicing overseas clients in
USD-stablecoins while their clients hold a different asset or only XLM. They want to be
paid without a bank wire's $25–45 fee and 3–5 day delay, without a card processor's 3–4 %
and reversal risk, and without negotiating a rate in a chat window at 11 pm.

## How it was built

* Python 3.12 + `stellar-sdk` 17. No front-end toolchain: the dashboard is vanilla
  HTML/CSS/JS served by `http.server`.
* Stellar **classic** operations only — change trust, payment, manage sell offer,
  path payment strict receive. No Soroban contract, so a judge can reproduce everything
  with one `pip install` and one command.
* 85 offline tests (`pytest`) with a scripted Horizon fake, covering quote selection and
  drift, reconciliation (wrong asset, partial payment, failed transaction, already-claimed
  hash, overpayment), receipt tampering, ledger/memo/destination/amount verification
  failures, the CLI lifecycle and the HTTP API.
* `orbit demo` performs a full testnet run in ~20 s and writes `demo-evidence.json`; the
  README's transaction table is generated from that file by
  `scripts/update_evidence.py`, so the document cannot drift from the chain.

## Evidence on testnet

The README lists every transaction with a Stellar Expert link: funding, trustline, the
DEX offer that provides liquidity, the path payment that settled a 250-asset invoice paid
in XLM, a direct payment in the invoice asset, both reconciliations, and the verified
receipt. `orbit verify <receipt>` prints six checks and `VERIFIED`.

## How Stellar's 2026 made this practical

* **More dollars on Stellar** (USDT0, USDe, YLDS alongside USDC/EURC/PYUSD) is what makes
  "invoice in a stablecoin" realistic for small merchants rather than a crypto-native
  niche.
* **Deeper order books and oracle-data infrastructure** (Reflector, RedStone, Pyth,
  Chainlink) mean a strict-receive quote for a small invoice is usually a real route
  rather than an empty book.
* **Muxed accounts and SEP-0007** are the unglamorous plumbing that make per-invoice
  addresses and a wallet-openable payment link possible without custom contract work.
* Farther out, the **x402/MPP agent-payment rails and smart accounts** point at the same
  reconciliation problem for machine payers — the muxed-address + receipt model here is
  designed to be the human-facing half of that.

## Honest limitations

* Testnet in the demo; no audit, no real money moved.
* Single-operator local store (`invoices.json`, atomic writes) — not a multi-tenant
  service.
* Partial payments stay pending (deliberately — no false "paid"); refunds cover
  overpayments only, and there is no expiry on a refund balance yet.
* Development started the day before the submission window opened (design, scaffolding,
  tests); every transaction in the evidence table was made inside the window.
* Local-currency (KRW) pricing is out of scope; it would need an oracle this project
  refuses to fake.

## Next

Expiry on refund balances → partial payments and partial refunds → multisig merchant accounts for studios →
a hosted static payment page for the QR → Soroban escrow for retainers, reusing the same
muxed-address reconciliation.

## Team

Solo — Kyubin Hwang (Incheon, Republic of Korea). Built with an AI assistant; all
transactions in the evidence section were signed and submitted by the project's own code.
