let isAdmin = false;
let currentAuditId = null;

function switchTab(tab, el) {
  document.querySelectorAll(".nav-item").forEach(n => n.classList.remove("active"));
  el.classList.add("active");
  document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
  document.getElementById("view-" + tab).classList.add("active");

  const titles = {
    command: ["Autonomous Site Safety & ERP Governance", "Real-time cross-verification of biometric check-ins, TBM permits & subcontractor invoices"],
    safety: ["TBM / LOA Safety Compliance Logs", "Worker sign-off audits and Letter of Authorization (LOA) hold enforcement"],
    budget: ["ERP FSM Budget & Subcontractor Guardrail", "Automated invoice cap verification and prevented overrun history"],
    ledger: ["Immutable Compliance Audit Ledger", "Persistent SQLite record of all site audits and executive HITL decisions"]
  };
  document.getElementById("h-title").textContent = titles[tab][0];
  document.getElementById("h-sub").textContent = titles[tab][1];
  loadHistory();
}

function toggleAdmin() {
  if (isAdmin) {
    isAdmin = false;
    document.getElementById("role-btn").textContent = "🔒 Viewer Mode • Unlock Admin";
    document.getElementById("role-btn").classList.remove("admin");
    document.getElementById("kpi-role").textContent = "Read-Only";
    document.getElementById("hitl-row").style.display = "none";
    return;
  }
  const k = prompt("Enter Developer Admin Key (DEV-2026):");
  if (k === "DEV-2026") {
    isAdmin = true;
    document.getElementById("role-btn").textContent = "🛡️ Admin Active • Lock";
    document.getElementById("role-btn").classList.add("admin");
    document.getElementById("kpi-role").textContent = "Admin Active";
    if (currentAuditId) document.getElementById("hitl-row").style.display = "flex";
  } else if (k !== null) {
    alert("Invalid Admin Key.");
  }
}

function setNode(id, cls, txt) {
  document.getElementById("node-" + id).className = "node " + cls;
  document.getElementById("st-" + id).textContent = txt;
}

async function submitCsvAudit(e) {
  e.preventDefault();
  const t0 = performance.now();
  const fd = new FormData(e.target);

  ["ingest", "safety", "budget", "action"].forEach(n => setNode(n, "", "Queued..."));
  setNode("ingest", "active", "Parsing CSV rows...");

  const res = await fetch("/upload-csv", { method: "POST", body: fd });
  const data = await res.json();
  currentAuditId = data.audit_id;

  setNode("ingest", "done", "✓ CSV Ingested");
  const hasS = data.findings.some(f => f.category.includes("Safety"));
  setNode("safety", hasS ? "alert" : "done", hasS ? "⚠ Breach Found" : "✓ Verified");
  const hasB = data.findings.some(f => f.category.includes("Budget"));
  setNode("budget", hasB ? "alert" : "done", hasB ? "⚠ Cap Exceeded" : "✓ Approved");
  setNode("action", data.findings.length ? "alert" : "done", data.findings.length ? "⚡ Report Sent" : "✓ Auto-Approved");

  document.getElementById("timer").textContent = "Audit #" + data.audit_id + " completed in " + ((performance.now() - t0) / 1000).toFixed(2) + "s";

  const pill = document.getElementById("res-pill");
  const box = document.getElementById("findings-box");
  const hitl = document.getElementById("hitl-row");

  if (!data.findings.length) {
    pill.className = "pill p-ok";
    pill.textContent = "100% COMPLIANT";
    box.innerHTML = '<div class="finding OK"><strong>AUTO-APPROVED (Audit #' + data.audit_id + '):</strong> All checked-in workers signed TBM logs and invoice is within FSM budget.</div>';
    hitl.style.display = "none";
  } else {
    pill.className = "pill p-bad";
    pill.textContent = data.findings.length + " VIOLATION(S)";
    box.innerHTML = data.findings.map(f => '<div class="finding ' + f.severity + '"><strong>[' + f.severity + '] ' + f.category + ':</strong> ' + f.issue + '<br><span style="color:#475569">Action: ' + f.recommended_action + '</span></div>').join("");
    hitl.style.display = isAdmin ? "flex" : "none";
  }

  document.getElementById("wa-out").textContent = data.notification_payload;
  document.getElementById("delivery-status").textContent = "Delivery Status: " + data.delivery_status;
  loadHistory();
}

async function recordDecision(dec) {
  if (!currentAuditId || !isAdmin) return;
  await fetch("/decision", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ audit_id: currentAuditId, decision: dec })
  });
  document.getElementById("hitl-row").style.display = "none";
  loadHistory();
}

async function loadHistory() {
  const res = await fetch("/history");
  const rows = await res.json();
  document.getElementById("kpi-audits").textContent = rows.length;

  const tb = document.getElementById("ledger-body");
  if (!rows.length) {
    tb.innerHTML = '<tr><td colspan="6" style="color:var(--muted)">No audits recorded yet.</td></tr>';
  } else {
    tb.innerHTML = rows.map(r => '<tr><td><strong>#' + r.id + '</strong></td><td>' + r.timestamp + '</td><td>' + r.site_id + '</td><td><span class="pill ' + (r.status === "COMPLIANT" ? "p-ok" : "p-bad") + '">' + r.status + '</span></td><td>' + r.findings_count + '</td><td><strong>' + r.decision + '</strong></td></tr>').join("");
  }

  const sList = [];
  const bList = [];
  rows.forEach(r => {
    const arr = JSON.parse(r.findings_json || "[]");
    arr.forEach(f => {
      const card = '<div class="finding ' + f.severity + '"><strong>Audit #' + r.id + ' (' + r.site_id + ' • ' + r.timestamp + ')</strong><br>' + f.issue + '<br><span style="color:#475569">Enforcement: ' + f.recommended_action + ' • Decision: <strong>' + r.decision + '</strong></span></div>';
      if (f.category.includes("Safety")) sList.push(card);
      if (f.category.includes("Budget")) bList.push(card);
    });
  });

  document.getElementById("safety-history-list").innerHTML = sList.length ? sList.join("") : '<div style="color:var(--muted);font-size:.85rem">No safety violations logged yet.</div>';
  document.getElementById("budget-history-list").innerHTML = bList.length ? bList.join("") : '<div style="color:var(--muted);font-size:.85rem">No FSM budget overruns logged yet.</div>';
}

loadHistory();
