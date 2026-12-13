# Running Orbit Invoice (agent instructions)

This file exists so an automated judge or another agent can run the project without
reading the CLI help. Everything runs on Stellar **testnet**; no accounts, no fees.

## 1. Install

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
```

## 2. Prove it runs (the important command)

```bash
python3 -m orbit demo
```

Expected: a list of `✓` steps, the last one `receipt issued and verified`, a line
`Result:   OK`, and a non-zero-size `.orbit/demo-evidence.json`. Exit code 0 means every
transaction was signed and submitted to `https://horizon-testnet.stellar.org`; 1 means a
step failed (the traceback names it).

The demo takes ~20 seconds. It funds three accounts via Friendbot, so it needs outbound
HTTPS to `horizon-testnet.stellar.org` and `friendbot.stellar.org`.

## 3. Verify a receipt against the chain

```bash
python3 -m orbit verify .orbit/receipts/INV-2026-0001.receipt.json
```

Expected: six `✓` lines (checksum, transaction, ledger, memo, destination, amount) and
`VERIFIED`. This re-reads the transaction from Horizon — it does not trust the file.

## 4. Dashboard

```bash
python3 -m orbit serve --port 8765
# GET http://127.0.0.1:8765/api/invoices
```

## 5. Tests

```bash
python3 -m pytest -q     # 79 passed
```

The tests never touch the network; `tests/conftest.py` contains the Horizon fake.

## 6. Regenerating the README evidence table

```bash
python3 -m orbit demo
python3 scripts/update_evidence.py .orbit/demo-evidence.json
```

## Notes for judges

- Every hash in the README links to `stellar.expert/explorer/testnet`.
- The merchant key is generated locally in `.orbit/keys/merchant.secret` (mode 0600).
  It is a testnet key with no value; `ORBIT_MERCHANT` overrides it.
- If `orbit demo` fails on the quote step with "no order-book path", the offer it just
  posted has not been ingested by path finding yet; the demo already retries for up to
  ~20 s, and a rerun is harmless (it issues new invoices).
