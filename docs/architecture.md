# Architecture

Orbit Invoice is a single-operator invoicing tool: a merchant runs it locally, issues
invoices, and reconciles payments from Stellar. It is deliberately small — nine modules,
one JSON store, one HTTP server — because the interesting part is the reconciliation
model, not infrastructure.

## Data flow

```
                 ┌──────────────────────────────────────────────────────────┐
                 │                        merchant host                     │
                 │                                                          │
  Horizon        │   ┌───────────┐   ┌────────────┐   ┌──────────────────┐  │
  ────────       │   │ quotes.py │   │ invoices.py│   │     web.py       │  │
  strict-receive │   │  quote    │◄──┤  store     │──►│  dashboard + API │  │
  paths ◄────────┼───┤  guard    │   │ (atomic)   │   │                  │  │
                 │   └─────┬─────┘   └─────┬──────┘   └──────────────────┘  │
                 │         │               │                                │
                 │   ┌─────▼─────┐   ┌─────▼──────┐   ┌──────────────────┐  │
  payments ──────┼──►│payments.py│   │reconcile.py│──►│   receipts.py    │  │
  (submit)       │   │ sign+send │   │ muxed match│   │ checksum + proof │  │
                 │   └───────────┘   └─────┬──────┘   └──────────────────┘  │
                 │                         │                               │
                 └─────────────────────────┼───────────────────────────────┘
                                           ▼
                                    Horizon /payments
```

Nothing in the app talks to an exchange, an FX API, or a database. The only external
dependency at runtime is Horizon.

## Why muxed accounts

SEP-23 packs a 64-bit id into an address: `M…` = (`G…`, id). Payments to `M…` credit `G…`
and Horizon reports `to_muxed_id` on the payment record.

The alternative — one merchant account plus a memo per invoice — fails in practice:

* wallets do not always surface memos, and a payer who omits one produces an
  unattributable payment;
* a memo is not part of the destination, so two invoices can be paid "to the same place"
  from the ledger's point of view;
* reconciliation must then guess: match on amount, timestamp, and sender, which breaks
  the moment two invoices have the same amount.

With a muxed id, the invoice identity is in the *address the payer paid*. The app still
attaches a text memo (`INV-2026-0001`) because humans and block explorers read it, but the
receipt check treats a missing memo as non-fatal and a wrong destination as fatal.

Ids are random 63-bit values, checked against the store so a collision cannot silently
merge two invoices. One account, thousands of invoices.

## Why strict-receive path payments

An invoice fixes the amount that must arrive. `path_payment_strict_receive` says "deliver
exactly `dest_amount`, spend at most `send_max`". The alternative, strict-send, fixes what
leaves the payer and lets the destination vary — which for an invoice means over-delivery
(we saw 252.5 arrive for a 250 invoice in an early build) and refund bookkeeping.

`send_max` comes from the quote plus `slippage_bps` (default 100 = 1 %). Because the quote
and the execution both come from Stellar's order books, there is no external rate to
disagree with — the risk is only the seconds between quoting and submitting, which is what
the cap covers.

`check_drift` covers the slower case: an invoice page shows a quote, the payer pays a
minute later. If the refreshed quote moved more than 150 bps, `orbit pay` refuses instead
of quietly charging more.

## Reconciliation rules

A payment settles an invoice when **all** of these hold:

1. record type is a payment or path payment (`payment`, `path_payment_strict_send`,
   `path_payment_strict_receive`);
2. the transaction succeeded;
3. `to` is the merchant account (or `to_muxed` is the invoice address);
4. `to_muxed_id` equals the invoice's id;
5. the asset string matches the invoice asset exactly (`XLM`, or `CODE:ISSUER`);
6. the amount is at least the invoice amount (partial payments keep the invoice open);
7. the transaction hash has not already been claimed by another invoice.

Rule 7 is what prevents one payment from settling two invoices after a crash between
"found payment" and "wrote store": reconciliation is idempotent because the claimed-hash
set is rebuilt from the store every run.

`paid` vs `overpaid` is recorded, not corrected: the merchant sees the difference
(`overpaid_by`) rather than the tool pretending the invoice matched exactly.

## Refunds

Overpayments are refunded with a claimable balance: the merchant deposits the excess and
names the payer as the single claimant. The money leaves the merchant immediately (no
accrued liability), the claimant needs no trustline change for an asset they already
received, and the balance id is stored on the invoice so both directions appear in the
receipt. The balance id is discovered through `/claimable_balances` because Horizon's
operation record for `create_claimable_balance` does not carry it.

## Receipts

A receipt is JSON with `schema`, the invoice snapshot, the settlement evidence, and a
`checksum` — SHA-256 over the canonical JSON (sorted keys, no whitespace) of everything
else. `orbit verify` does two independent things:

1. recompute the checksum (detects any edit, including whitespace-normalised ones);
2. re-read the transaction, its ledger, its memo, and its payment operations from Horizon
   and check the destination address, asset, and amount.

A receipt therefore cannot be forged by editing a file, and cannot point at a transaction
that does not exist. It is a convenience over "here is a tx hash" — the hash is still in
there for anyone who prefers the explorer.

## Failure modes considered

| Failure | Behaviour |
| --- | --- |
| No order book for the invoice asset | `NoPathError` with an actionable message; nothing is submitted |
| Offer just posted, not yet visible to path finding | `wait_for_quote` retries for ~20 s |
| Price moved between quote and submit | `send_max` caps the spend; the operation fails rather than overpaying |
| Price moved between invoice view and payment | `check_drift` refuses beyond 150 bps |
| Wrong asset paid | not matched; invoice stays open |
| Partial payment | not matched (deliberate: no false "paid" status) |
| Failed transaction | ignored (`transaction_successful` is false) |
| Two invoices, one payment | claimed-hash set prevents double settlement |
| Overpayment | recorded as `overpaid`, refunded as a claimable balance to the payer |
| Refund already issued | second `orbit refund` refuses (idempotent per invoice) |
| Edited receipt | checksum mismatch |
| Corrupt store file | explicit `InvoiceError`, not silent data loss; writes are atomic via `os.replace` |

## Deliberate non-goals

* **No Soroban.** Classic operations keep the whole flow reproducible with one SDK and
  make the reconciliation model the subject rather than contract plumbing.
* **No hosted service.** A merchant key on a server implies custody, compliance, and
  operational risk this project is not trying to solve.
* **No FX oracle.** If the asset has no DEX liquidity, the honest answer is "no route",
  not a number from somewhere else.
