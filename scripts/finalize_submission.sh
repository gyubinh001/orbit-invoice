#!/usr/bin/env bash
# Run this AFTER the Full Orbit submission window opens
# (2026-12-14 16:00 UTC = 2026-12-15 01:00 KST).
#
# It re-runs the end-to-end testnet demo, regenerates the README evidence table
# from that run, re-runs the tests, and pushes. Then it prints the submission
# checklist so the BUIDL can be filed immediately.
set -euo pipefail

cd "$(dirname "$0")/.."

# fresh state so invoice numbers start at INV-2026-0001 in the submitted evidence
rm -rf .orbit

echo "== 1/5  testnet demo (real transactions) =="
python3 -m orbit demo

echo
echo "== 2/5  README evidence from this run =="
python3 scripts/update_evidence.py .orbit/demo-evidence.json

echo
echo "== 3/5  tests =="
python3 -m pytest -q

echo
echo "== 4/5  commit + push =="
git add -A
if git diff --cached --quiet; then
  echo "nothing to commit (no changes since the last evidence run)"
else
  git commit -m "testnet evidence: Full Orbit submission run ($(date -u +%Y-%m-%dT%H:%MZ))"
fi
git push origin main

echo
echo "== 5/5  submission checklist =="
cat <<'CHECKLIST'
  DoraHacks BUIDL → https://dorahacks.io/hackathon/stellar-hacks-full-orbit/detail
  [ ] Submit Build (enabled from 2026-12-15 01:00 KST)
  [ ] Name:        Orbit Invoice
  [ ] Tagline:     Invoice in the asset you think in, get paid in the asset your client holds.
  [ ] GitHub:      https://github.com/gyubinh001/orbit-invoice
  [ ] Description: docs/submission.md (paste sections "What it does" → "Team")
  [ ] Logo:        docs/logo.png
  [ ] Hashes:      the settlements table at the top of README.md (this run)
  [ ] Save the BUIDL URL + screenshot of the submitted page as evidence

  After submitting, verify from a logged-out browser that the repo and the
  README render, then record the BUIDL link in docs/hackathons.md.
CHECKLIST
