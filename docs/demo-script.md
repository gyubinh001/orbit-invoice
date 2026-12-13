# Demo script (60–90 s, optional video)

A demo video is optional for Full Orbit; the README carries the evidence. If one is
recorded, this is the script that matches what the tool actually prints. No claim here
goes beyond what `orbit demo` does.

| # | Time | Screen | Say / show |
| --- | --- | --- | --- |
| 1 | 0:00–0:08 | `README.md` top | "Freelancers invoice in a stablecoin, but their clients hold something else. Orbit Invoice closes that gap on Stellar." |
| 2 | 0:08–0:18 | terminal: `python3 -m orbit demo` starting | "One command. It funds three testnet accounts and issues a demo asset." |
| 3 | 0:18–0:28 | terminal: `invoice issued` lines | "Each invoice gets its own muxed address — the invoice id is inside the address, not a memo the payer can forget." |
| 4 | 0:28–0:38 | terminal: `quote from the order book` | "The client holds only XLM, so the app quotes the cheapest strict-receive route from Horizon's own order books: 30.2 XLM to deliver exactly 250." |
| 5 | 0:38–0:48 | terminal: `path payment submitted` | "Strict-receive: deliver exactly the invoice amount, spend at most the quote plus one percent. Atomic — no half-paid invoices." |
| 6 | 0:48–0:58 | terminal: `reconciled` lines | "Reconciliation matches on the muxed id, the asset, and the amount — wrong asset, partial payment, failed transaction all stay open." |
| 7 | 0:58–1:08 | terminal: `orbit verify` output | "The receipt is a JSON file with a SHA-256 checksum. Verify re-reads the transaction from Horizon — six checks, all on chain." |
| 8 | 1:08–1:18 | dashboard (`orbit serve`) | "The dashboard is the same store: outstanding, settled, and a QR code for the payment URI." |
| 9 | 1:18–1:28 | stellar.expert tx page | "Every hash in the README opens on Stellar Expert." |

## Recording notes

- Terminal font ≥ 16 pt; dark background; the tool's own output is the star.
- Do not narrate numbers that are not on screen for that run — the demo mints new
  invoices and a new quote each time.
- If a voice track is used, a TTS voice is fine and should be disclosed in the
  description ("narrated with a synthetic voice"). No third-party music.
- 1080p, H.264, ≤ 3 minutes; upload unlisted or public to YouTube and link it.
