.PHONY: install test demo serve verify evidence

install:
	python3 -m pip install -r requirements.txt

test:
	python3 -m pytest -q

demo:
	python3 -m orbit demo

serve:
	python3 -m orbit serve

verify:
	python3 -m orbit verify .orbit/receipts/INV-2026-0001.receipt.json

evidence: demo
	python3 scripts/update_evidence.py .orbit/demo-evidence.json
