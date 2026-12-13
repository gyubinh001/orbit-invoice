#!/usr/bin/env python3
"""Rewrite the evidence block in README.md from a demo-evidence.json file.

Keeping the README's hashes generated from the actual run means the document a
judge reads cannot drift from the transactions that were submitted.  Run it
after `orbit demo`:

    python3 scripts/update_evidence.py .orbit/demo-evidence.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

START = "<!-- EVIDENCE:START -->"
END = "<!-- EVIDENCE:END -->"

ROOT = Path(__file__).resolve().parent.parent


def render(evidence: dict) -> str:
    accounts = evidence.get("accounts", {})
    settlements = evidence.get("settlements", [])
    receipt = evidence.get("receipt", {})

    lines = [
        START,
        "",
        f"Network **{evidence['network']}** · run at `{evidence['started_at']}` · "
        f"`orbit demo --amount {evidence.get('amount', '250')}`",
        "",
        "| Role | Account |",
        "| --- | --- |",
    ]
    for role, address in accounts.items():
        lines.append(f"| {role} | [`{address}`](https://stellar.expert/explorer/testnet/account/{address}) |")

    lines += [
        "",
        "| Step | Transaction |",
        "| --- | --- |",
    ]
    for step in evidence.get("steps", []):
        tx = step.get("tx_hash")
        if not tx:
            continue
        label = step["step"] + (f" {step['invoice']}" if step.get("invoice") else "")
        lines.append(f"| {label} | [`{tx[:16]}…`](https://stellar.expert/explorer/testnet/tx/{tx}) |")

    lines += ["", "### Settlements", "", "| Invoice | Amount | Status | Transaction |", "| --- | --- | --- | --- |"]
    for item in settlements:
        lines.append(
            f"| {item['number']} | {item['paid_amount']} {item['asset'].split(':')[0]} | {item['status']} | "
            f"[`{item['tx_hash'][:16]}…`](https://stellar.expert/explorer/testnet/tx/{item['tx_hash']}) |"
        )

    if receipt:
        checks = ", ".join(f"{check['name']} {'✓' if check['ok'] else '✗'}" for check in receipt.get("checks", []))
        lines += [
            "",
            f"Receipt `{receipt.get('path', '')}` — checksum `{receipt.get('checksum', '')[:24]}…`, "
            f"`orbit verify` → {'VERIFIED' if all(c['ok'] for c in receipt.get('checks', [])) else 'FAILED'} ({checks}).",
        ]

    lines += ["", END]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    evidence_path = Path(argv[1] if len(argv) > 1 else ".orbit/demo-evidence.json")
    readme_path = ROOT / "README.md"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    block = render(evidence)

    text = readme_path.read_text(encoding="utf-8")
    if START in text and END in text:
        head, rest = text.split(START, 1)
        _, tail = rest.split(END, 1)
        text = head + block + tail
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    readme_path.write_text(text, encoding="utf-8")
    print(f"README evidence updated from {evidence_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
