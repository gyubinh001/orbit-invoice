// Orbit Invoice dashboard — plain ES modules, no build step.
const rowsEl = document.getElementById("rows");
const statsEl = document.getElementById("stats");
const netEl = document.getElementById("net");
const emptyEl = document.getElementById("empty");
const reconcileBtn = document.getElementById("reconcile");
const dialog = document.getElementById("detail");
const detailBody = document.getElementById("detail-body");

const money = (value) => {
  const n = Number(value);
  return Number.isFinite(n) ? n.toLocaleString(undefined, { maximumFractionDigits: 4 }) : value;
};

function badge(status) {
  return `<span class="badge ${status}">${status}</span>`;
}

async function load() {
  const response = await fetch("/api/invoices");
  const data = await response.json();
  netEl.textContent = `${data.network} · ${data.merchant ? data.merchant.slice(0, 10) + "…" : "no merchant key"}`;

  const summary = data.summary || {};
  statsEl.innerHTML = `
    <div class="card"><div class="label">Open</div><div class="value">${summary.pending ?? 0}</div><div class="hint">invoices awaiting payment</div></div>
    <div class="card"><div class="label">Outstanding</div><div class="value">${money(summary.outstanding ?? 0)}</div><div class="hint">denominated amount</div></div>
    <div class="card"><div class="label">Settled</div><div class="value">${money(summary.settled ?? 0)}</div><div class="hint">received on chain</div></div>
    <div class="card"><div class="label">Total</div><div class="value">${summary.count ?? 0}</div><div class="hint">in this store</div></div>
  `;

  if (!data.invoices || data.invoices.length === 0) {
    rowsEl.innerHTML = "";
    emptyEl.hidden = false;
    return;
  }
  emptyEl.hidden = true;
  rowsEl.innerHTML = data.invoices
    .map(
      (inv) => `
      <tr data-number="${inv.number}">
        <td class="mono">${inv.number}</td>
        <td>${inv.client || "—"}</td>
        <td class="mono">${money(inv.amount)} <span style="color:var(--muted)">${inv.asset.split(":")[0]}</span></td>
        <td>${badge(inv.status)}${inv.overdue ? " <span class='badge pending'>overdue</span>" : ""}</td>
        <td class="mono" style="color:var(--muted)">${inv.payment_address.slice(0, 12)}…${inv.payment_address.slice(-6)}</td>
        <td>${inv.explorer ? `<a href="${inv.explorer}" target="_blank" rel="noreferrer" onclick="event.stopPropagation()">tx ↗</a>` : ""}</td>
      </tr>`
    )
    .join("");
}

async function show(number) {
  const response = await fetch(`/api/invoices/${encodeURIComponent(number)}`);
  const inv = await response.json();
  const settlement = inv.payment
    ? `<dt>Transaction</dt><dd><a href="${inv.explorer}" target="_blank" rel="noreferrer">${inv.payment.tx_hash}</a></dd>
       <dt>Paid</dt><dd>${money(inv.payment.paid_amount)} ${inv.asset.split(":")[0]} (ledger ${inv.payment.ledger})</dd>
       <dt>Payer</dt><dd>${inv.payment.payer}</dd>`
    : `<dt>Status</dt><dd>waiting for a payment to the address below</dd>`;
  detailBody.innerHTML = `
    <h3>${inv.number}</h3>
    <p style="color:var(--muted);margin:0">${inv.description || ""}${inv.client ? " · " + inv.client : ""}</p>
    <dl class="kv">
      <dt>Amount</dt><dd>${money(inv.amount)} ${inv.asset}</dd>
      <dt>Payment address</dt><dd>${inv.payment_address}</dd>
      <dt>Reference memo</dt><dd>${inv.number}</dd>
      ${settlement}
    </dl>
    <img class="qr" src="/qr/${encodeURIComponent(inv.number)}.png" alt="QR for ${inv.number}" />
    <p class="mono" style="color:var(--muted);font-size:12px;word-break:break-all">${inv.payment_uri}</p>
  `;
  dialog.showModal();
}

rowsEl.addEventListener("click", (event) => {
  const row = event.target.closest("tr[data-number]");
  if (row) show(row.dataset.number);
});

document.getElementById("close").addEventListener("click", () => dialog.close());

reconcileBtn.addEventListener("click", async () => {
  reconcileBtn.disabled = true;
  const label = reconcileBtn.textContent;
  reconcileBtn.textContent = "Checking Horizon…";
  try {
    const response = await fetch("/api/reconcile", { method: "POST" });
    const data = await response.json();
    const changed = data.changes || [];
    toast(
      changed.length
        ? `Settled ${changed.length}: ${changed.map((c) => c.number).join(", ")}`
        : data.error || "No new payments yet"
    );
    await load();
  } finally {
    reconcileBtn.disabled = false;
    reconcileBtn.textContent = label;
  }
});

function toast(message) {
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = message;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

load().catch((error) => {
  netEl.textContent = "offline";
  console.error(error);
});
