/* Dedicated District Officer & State Admin Portal Logic */

let officerToken = localStorage.getItem("janvaani_officer_token") || null;
let currentOfficer = null;
let activeFilters = {
  status: "",
  district: "",
  search: "",
};
let officerSearchTimer = null;

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

document.addEventListener("DOMContentLoaded", () => {
  if (officerToken) {
    verifyOfficerSession();
  }
  setInterval(() => {
    if (officerToken && currentOfficer) {
      loadOfficerDashboard();
    }
  }, 10000);
});

function quickFillOfficer(id, pw = "demo123") {
  document.getElementById("officerIdInput").value = id;
  document.getElementById("officerPassInput").value = pw;
}

async function loginOfficer() {
  const errEl = document.getElementById("officerLoginErr");
  errEl.classList.add("hidden");
  const officer_id = document.getElementById("officerIdInput").value.trim();
  const password = document.getElementById("officerPassInput").value;
  const res = await fetch("/api/auth/officer/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ officer_id, password }),
  });
  if (!res.ok) {
    errEl.textContent = "Invalid Officer ID or Password.";
    errEl.classList.remove("hidden");
    return;
  }
  const data = await res.json();
  officerToken = data.officer_token;
  localStorage.setItem("janvaani_officer_token", officerToken);
  showOfficerDashboard(data.officer);
}

async function verifyOfficerSession() {
  const res = await fetch("/api/auth/officer/me", {
    headers: { "X-Officer-Token": officerToken },
  });
  if (!res.ok) {
    officerLogout();
    return;
  }
  const data = await res.json();
  showOfficerDashboard(data.officer);
}

function officerLogout() {
  officerToken = null;
  currentOfficer = null;
  activeFilters = { status: "", district: "", search: "" };
  localStorage.removeItem("janvaani_officer_token");
  document.getElementById("officerLoginCard").classList.remove("hidden");
  document.getElementById("officerDashboard").classList.add("hidden");
  document.getElementById("officerLogoutBtn").classList.add("hidden");
  const alertEl = document.getElementById("tokenSuccessAlert");
  if (alertEl) alertEl.classList.add("hidden");
  setHistorySourceFilter("all");
  switchOfficerTab("triage");
}

function showOfficerDashboard(officer) {
  currentOfficer = officer;
  document.getElementById("officerLoginCard").classList.add("hidden");
  document.getElementById("officerDashboard").classList.remove("hidden");
  document.getElementById("officerLogoutBtn").classList.remove("hidden");

  const isAdmin = officer.district === "ALL";
  document.getElementById("officerDistrictBadge").textContent = isAdmin
    ? "ALL DISTRICTS · STATE ADMIN"
    : `${officer.district.toUpperCase()} DISTRICT`;
  document.getElementById("officerNameText").textContent = officer.full_name;
  document.getElementById("officerDeptText").textContent = `(${officer.department})`;

  const distWrap = document.getElementById("officerDistrictFilterWrap");
  if (distWrap) {
    distWrap.classList.toggle("hidden", !isAdmin);
  }

  const raiseBadge = document.getElementById("raiseOfficerBadge");
  if (raiseBadge) {
    raiseBadge.textContent = `${officer.full_name} (${officer.department})`;
  }
  const tokenDist = document.getElementById("tokenDistrict");
  if (tokenDist) {
    if (!isAdmin) {
      tokenDist.value = officer.district;
      tokenDist.disabled = true;
    } else {
      tokenDist.disabled = false;
    }
  }

  syncFilterControls();
  loadOfficerDashboard();
  loadTokenHistory();
}

function syncFilterControls() {
  const sel = document.getElementById("officerStatusFilter");
  if (sel) sel.value = activeFilters.status;
  const dSel = document.getElementById("officerDistrictFilter");
  if (dSel) dSel.value = activeFilters.district;
  const sInp = document.getElementById("officerSearchInput");
  if (sInp && sInp.value !== activeFilters.search) sInp.value = activeFilters.search;

  const pills = document.querySelectorAll("#officerStatusPills [data-status-filter]");
  pills.forEach((btn) => {
    const val = btn.getAttribute("data-status-filter") || "";
    if (val === activeFilters.status) {
      btn.className = "px-2.5 py-1 rounded-lg text-xs font-bold bg-indigo-600 text-white";
    } else {
      btn.className = "px-2.5 py-1 rounded-lg text-xs font-semibold bg-white border border-slate-300 text-slate-700 hover:bg-slate-100";
    }
  });
}

function setStatusFilter(statusVal) {
  activeFilters.status = statusVal || "";
  syncFilterControls();
  loadOfficerDashboard();
}

function onStatusSelectChange(val) {
  activeFilters.status = val || "";
  syncFilterControls();
  loadOfficerDashboard();
}

function onDistrictFilterChange(val) {
  activeFilters.district = val || "";
  loadOfficerDashboard();
}

function onSearchFilterInput(val) {
  activeFilters.search = val || "";
  clearTimeout(officerSearchTimer);
  officerSearchTimer = setTimeout(() => loadOfficerDashboard(), 250);
}

function clearOfficerFilters() {
  activeFilters = { status: "", district: "", search: "" };
  syncFilterControls();
  loadOfficerDashboard();
}

function buildCitizenAttributionHtml(t) {
  const hasCitizenRecord = Boolean(t.citizen_id || t.citizen_user_id || t.citizen_phone || t.citizen_email);
  const name = t.citizen_name || (hasCitizenRecord ? "Registered Citizen" : "Public Voice / Seeded Complaint");
  const details = [];
  if (t.citizen_user_id) details.push(`ID: @${t.citizen_user_id}`);
  if (t.citizen_phone) details.push(`Phone: ${t.citizen_phone}`);
  if (t.citizen_email) details.push(`Email: ${t.citizen_email}`);
  if (t.citizen_district) details.push(`Home District: ${t.citizen_district}`);

  const kycBadge = t.citizen_kyc_verified
    ? `<span class="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-bold text-[11px]">KYC Verified</span>`
    : hasCitizenRecord
      ? `<span class="px-2 py-0.5 rounded-full bg-slate-200 text-slate-700 font-semibold text-[11px]">Citizen Account</span>`
      : `<span class="px-2 py-0.5 rounded-full bg-slate-200 text-slate-600 font-semibold text-[11px]">Unregistered / Seeded</span>`;

  return `
    <div class="p-2.5 rounded-lg bg-white border border-slate-200 flex flex-wrap items-center justify-between gap-2 text-xs">
      <div class="space-y-0.5">
        <div>
          <span class="text-slate-500 font-semibold">Submitted by:</span>
          <strong class="text-slate-900">${escapeHtml(name)}</strong>
        </div>
        ${details.length > 0 ? `<div class="text-[11px] text-slate-600">${escapeHtml(details.join(" · "))}</div>` : ""}
      </div>
      <div>${kycBadge}</div>
    </div>
  `;
}

async function loadOfficerDashboard() {
  if (!officerToken) return;
  const params = new URLSearchParams();
  if (activeFilters.status) params.set("status", activeFilters.status);
  if (currentOfficer?.district === "ALL" && activeFilters.district) {
    params.set("district", activeFilters.district);
  }
  if (activeFilters.search && activeFilters.search.trim()) {
    params.set("search", activeFilters.search.trim());
  }
  const qs = params.toString();
  const ticketsUrl = qs ? `/api/officer/tickets?${qs}` : "/api/officer/tickets";

  const [tRes, bRes, vRes] = await Promise.all([
    fetch(ticketsUrl, { headers: { "X-Officer-Token": officerToken } }),
    fetch("/api/officer/briefings"),
    fetch("/api/vigilance/summary"),
  ]);
  if (tRes.status === 401) {
    officerLogout();
    return;
  }
  const tData = await tRes.json();
  const bData = await bRes.json();
  const vData = await vRes.json();

  const k = tData.kpis || {};
  document.getElementById("officerKpis").innerHTML = [
    ["Total", k.total ?? 0, "bg-white"],
    ["New / Submitted", k.submitted ?? 0, "bg-amber-50 text-amber-900 border-amber-200"],
    ["In Progress", k.in_progress ?? 0, "bg-sky-50 text-sky-900 border-sky-200"],
    ["Critical", k.critical ?? 0, "bg-red-50 text-red-700 border-red-200"],
    ["Pending Verify", k.pending_verify ?? 0, "bg-yellow-50 text-yellow-800 border-yellow-200"],
    ["Reopened", k.reopened ?? 0, "bg-orange-50 text-orange-800 border-orange-200"],
    ["Escalated", k.escalated ?? 0, "bg-purple-50 text-purple-800 border-purple-200"],
    ["Resolved", k.resolved ?? 0, "bg-emerald-50 text-emerald-700 border-emerald-200"],
  ].map(([lbl, val, cls]) => `<div class="p-3 rounded-xl border ${cls}"><div class="text-[11px] font-semibold opacity-80">${lbl}</div><div class="text-2xl font-bold">${val}</div></div>`).join("");

  const newBanner = document.getElementById("newComplaintsBanner");
  if ((k.submitted ?? 0) > 0) {
    newBanner.classList.remove("hidden");
    newBanner.innerHTML = `
      <div class="text-xs font-bold">
        <span class="px-2 py-0.5 rounded bg-orange-500 text-white mr-2">NEW</span>
        ${k.submitted} newly submitted complaint${k.submitted === 1 ? "" : "s"} awaiting officer assignment.
      </div>
      <button type="button" onclick="setStatusFilter('SUBMITTED')" class="px-3 py-1 rounded-lg bg-amber-900 text-white text-xs font-semibold hover:bg-amber-800">
        View Newly Created (${k.submitted})
      </button>
    `;
  } else {
    newBanner.classList.add("hidden");
  }

  const banner = document.getElementById("clusterBanner");
  if (tData.clusters && tData.clusters.length > 0) {
    banner.classList.remove("hidden");
    banner.innerHTML = `<strong class="text-sm">ACTIVE WARD CLUSTER ALERTS:</strong> ` +
      tData.clusters.map((c) => `<span class="ml-2 px-2 py-0.5 rounded bg-red-600 text-white text-xs font-bold">${escapeHtml(c.ward)} — ${escapeHtml(c.department)} (${c.report_count} Reports Merged)</span>`).join("");
  } else {
    banner.classList.add("hidden");
  }

  const tickets = tData.tickets || [];
  const countEl = document.getElementById("officerFilterCount");
  if (countEl) {
    countEl.textContent = `Showing ${tickets.length} ticket${tickets.length === 1 ? "" : "s"}`;
  }

  document.getElementById("officerTicketList").innerHTML = tickets.length === 0
    ? `<p class="text-sm text-slate-500 p-4 rounded-xl bg-slate-50 border border-slate-200">No complaints match the current filter.</p>`
    : tickets.map((t) => {
      const isNew = t.status === "SUBMITTED";
      const isPendingVerify = t.status === "PENDING_VERIFY";
      const isResolved = t.status === "RESOLVED";
      const cardCls = isNew
        ? "border-orange-300 bg-orange-50/40"
        : isPendingVerify
          ? "border-amber-300 bg-amber-50/30"
          : isResolved
            ? "border-emerald-200 bg-emerald-50/20"
            : "border-slate-200 bg-slate-50";

      const statusBadgeCls = isNew
        ? "bg-orange-500 text-white"
        : t.status === "IN_PROGRESS"
          ? "bg-sky-100 text-sky-900"
          : isPendingVerify
            ? "bg-amber-100 text-amber-900"
            : isResolved
              ? "bg-emerald-100 text-emerald-800"
              : "bg-rose-100 text-rose-800";

      return `
        <div class="p-4 rounded-xl border ${cardCls} space-y-2.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="font-bold text-sm text-slate-900">
              ${isNew ? `<span class="mr-1.5 px-2 py-0.5 rounded bg-orange-600 text-white text-[11px] font-extrabold">NEW</span>` : ""}
              ${escapeHtml(t.tracking_id)} · ${escapeHtml(t.district)} · ${escapeHtml(t.ward)} · ${escapeHtml(t.department)}
            </div>
            <div class="flex flex-wrap gap-1.5 text-xs">
              <span class="px-2 py-0.5 rounded font-bold ${t.urgency === "CRITICAL" ? "bg-red-600 text-white" : "bg-slate-200 text-slate-800"}">${escapeHtml(t.urgency)}</span>
              <span class="px-2 py-0.5 rounded font-semibold ${statusBadgeCls}">${escapeHtml(t.status)}</span>
              <span class="px-2 py-0.5 rounded bg-white border">Cluster: ${t.cluster_count}</span>
              ${t.reopen_count > 0 ? `<span class="px-2 py-0.5 rounded bg-rose-100 text-rose-800 font-bold">Reopens: ${t.reopen_count}</span>` : ""}
            </div>
          </div>

          ${buildCitizenAttributionHtml(t)}

          <div class="text-xs text-slate-800"><strong>English:</strong> ${escapeHtml(t.english_translation)}</div>
          <div class="text-xs text-slate-500"><strong>Original (${escapeHtml(t.detected_language)}):</strong> ${escapeHtml(t.cleaned_transcript)}</div>
          ${t.landmark ? `<div class="text-xs text-slate-600"><strong>Landmark:</strong> ${escapeHtml(t.landmark)}</div>` : ""}
          <div class="text-xs text-slate-600 flex flex-wrap gap-3">
            <span><strong>Assigned:</strong> ${escapeHtml(t.assigned_officer || "Unassigned")}</span>
            ${t.officer_notes ? `<span><strong>Notes:</strong> ${escapeHtml(t.officer_notes)}</span>` : ""}
          </div>

          <div class="flex flex-wrap items-center gap-2 pt-1">
            ${!isResolved ? `
              <button onclick="officerUpdate('${escapeHtml(t.tracking_id)}', 'IN_PROGRESS')" class="px-3 py-1.5 rounded-lg bg-slate-800 text-white text-xs font-semibold hover:bg-slate-700">
                Assign &amp; Start Work
              </button>
              <button onclick="officerUpdate('${escapeHtml(t.tracking_id)}', 'RESOLVED')" class="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700">
                Mark Done
              </button>
            ` : `
              <span class="px-2.5 py-1 rounded-lg bg-emerald-100 text-emerald-800 text-xs font-bold">Citizen Confirmed Resolved</span>
            `}
            ${isPendingVerify ? `<span class="text-[11px] font-semibold text-amber-800">Awaiting citizen verification</span>` : ""}
            <a href="/api/tickets/${encodeURIComponent(t.tracking_id)}/pdf" target="_blank" class="px-2.5 py-1.5 rounded-lg bg-white border border-slate-300 text-xs font-semibold hover:bg-slate-100">PDF</a>
          </div>
        </div>
      `;
    }).join("");

  document.getElementById("briefingList").innerHTML = (bData.briefings || []).slice(0, 3).map((b) =>
    `<div class="p-2 rounded bg-indigo-50 border border-indigo-200"><strong>${escapeHtml(b.title)}</strong><br>${escapeHtml(b.summary)}<br><span class="text-indigo-700">Linked: ${escapeHtml((b.linked_ticket_ids || []).join(", "))}</span></div>`
  ).join("");

  document.getElementById("vigilanceList").innerHTML = (vData.hotspots || []).map((h) =>
    `<div class="p-2 rounded bg-rose-50 border border-rose-200 flex justify-between"><span>${escapeHtml(h.ward)}</span><strong>${h.report_count} alerts (Avg Rs ${h.avg_demanded_amount})</strong></div>`
  ).join("");
}

async function officerUpdate(trackingId, status) {
  if (!officerToken) return;
  const payload = { status };
  if (currentOfficer?.full_name) {
    payload.assigned_officer = currentOfficer.full_name;
  }
  const res = await fetch(`/api/officer/tickets/${encodeURIComponent(trackingId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", "X-Officer-Token": officerToken },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    alert(err.detail || "Unable to update ticket status");
    return;
  }
  await loadOfficerDashboard();
}

async function syncWisprBriefing() {
  const res = await fetch("/api/officer/wispr-sync", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      ward: document.getElementById("mcpWard").value,
      title: document.getElementById("mcpTitle").value,
      summary: document.getElementById("mcpSummary").value,
      source: "wispr_mcp",
    }),
  });
  if (!res.ok) {
    alert("Failed to sync Wispr briefing");
    return;
  }
  await loadOfficerDashboard();
}

/* -------------------------------------------------------------
 * Tab Navigation (Triage Feed, Raise Token Desk, Token History)
 * ------------------------------------------------------------- */
let currentOfficerTab = "triage";
let historySourceFilter = "all";
let historySearchTimer = null;

function switchOfficerTab(tabName) {
  currentOfficerTab = tabName;
  const triageTab = document.getElementById("officerTriageTab");
  const raiseTab = document.getElementById("officerRaiseTab");
  const historyTab = document.getElementById("officerHistoryTab");
  const adminTab = document.getElementById("officerAdminTab");

  const btnTriage = document.getElementById("tabBtnTriage");
  const btnRaise = document.getElementById("tabBtnRaise");
  const btnHistory = document.getElementById("tabBtnHistory");
  const btnAdmin = document.getElementById("tabBtnAdmin");

  if (triageTab) triageTab.classList.toggle("hidden", tabName !== "triage");
  if (raiseTab) raiseTab.classList.toggle("hidden", tabName !== "raise");
  if (historyTab) historyTab.classList.toggle("hidden", tabName !== "history");
  if (adminTab) adminTab.classList.toggle("hidden", tabName !== "admin");

  const activeCls = "px-4 py-2 rounded-xl text-xs font-bold bg-indigo-600 text-white shadow-sm transition";
  const inactiveCls = "px-4 py-2 rounded-xl text-xs font-semibold bg-white border border-slate-300 text-slate-700 hover:bg-slate-100 transition";

  if (btnTriage) btnTriage.className = tabName === "triage" ? activeCls : inactiveCls;
  if (btnRaise) btnRaise.className = tabName === "raise" ? activeCls : inactiveCls;
  if (btnHistory) btnHistory.className = tabName === "history" ? activeCls : inactiveCls;
  if (btnAdmin) btnAdmin.className = tabName === "admin" ? activeCls : inactiveCls;

  if (tabName === "history") {
    loadTokenHistory();
  } else if (tabName === "triage") {
    loadOfficerDashboard();
  } else if (tabName === "admin") {
    loadAdminDashboard();
  }
}

/* -------------------------------------------------------------
 * Raise & Store Grievance Token Desk
 * ------------------------------------------------------------- */
async function submitOfficerToken() {
  if (!officerToken) return;

  const btn = document.getElementById("submitTokenBtn");
  const alertEl = document.getElementById("tokenSuccessAlert");
  alertEl.classList.add("hidden");

  const citizen_name = document.getElementById("tokenCitizenName").value.trim() || "Walk-in Citizen";
  const citizen_phone = document.getElementById("tokenCitizenPhone").value.trim() || null;
  const district = document.getElementById("tokenDistrict").value;
  const ward = document.getElementById("tokenWard").value.trim();
  const department = document.getElementById("tokenDepartment").value;
  const urgency = document.getElementById("tokenUrgency").value;
  const landmark = document.getElementById("tokenLandmark").value.trim() || null;
  const description = document.getElementById("tokenDescription").value.trim();
  const officer_notes = document.getElementById("tokenOfficerNotes").value.trim() || null;

  if (!ward || !description) {
    alert("Please fill in the Ward and Grievance Description.");
    return;
  }

  btn.disabled = true;
  btn.textContent = "Generating & Storing...";

  try {
    const res = await fetch("/api/officer/tokens", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Officer-Token": officerToken,
      },
      body: JSON.stringify({
        citizen_name,
        citizen_phone,
        district,
        ward,
        department,
        urgency,
        landmark,
        description,
        officer_notes,
      }),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      alert(err.detail || "Failed to generate token.");
      return;
    }

    const data = await res.json();
    const token = data.ticket;

    alertEl.innerHTML = `
      <div class="flex items-start justify-between gap-3">
        <div>
          <span class="px-2 py-0.5 rounded bg-emerald-600 text-white font-extrabold text-[11px]">STORED IN LEDGER</span>
          <h4 class="text-sm font-bold text-emerald-950 mt-1">Official Token Generated: <span class="font-mono text-indigo-700">${escapeHtml(data.token_id)}</span></h4>
          <p class="text-xs text-emerald-800">Assigned to: <strong>${escapeHtml(token.assigned_officer || currentOfficer.full_name)}</strong> · ${escapeHtml(token.department)} · ${escapeHtml(token.ward)}</p>
        </div>
        <div class="flex flex-wrap gap-2">
          <button type="button" onclick="showTokenHistoryModal('${escapeHtml(data.token_id)}')" class="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-bold hover:bg-indigo-700">
            View Audit Trail
          </button>
          <a href="/api/tickets/${encodeURIComponent(data.token_id)}/pdf" target="_blank" class="px-3 py-1.5 rounded-lg bg-white border border-emerald-300 text-emerald-900 text-xs font-bold hover:bg-emerald-50">
            PDF Receipt
          </a>
        </div>
      </div>
    `;
    alertEl.classList.remove("hidden");

    // Reset description & notes
    document.getElementById("tokenDescription").value = "";
    document.getElementById("tokenLandmark").value = "";
    document.getElementById("tokenOfficerNotes").value = "";

    // Refresh history and triage in background
    loadTokenHistory();
    loadOfficerDashboard();
  } catch (err) {
    alert("Network error while generating token: " + err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Generate & Store Official Token";
  }
}

/* -------------------------------------------------------------
 * Token History & Audit Log Desk
 * ------------------------------------------------------------- */
function setHistorySourceFilter(source) {
  historySourceFilter = source;
  const btnAll = document.getElementById("hFilterAll");
  const btnOff = document.getElementById("hFilterOfficer");
  const btnCit = document.getElementById("hFilterCitizen");

  const act = "px-2.5 py-1 rounded-lg text-xs font-bold bg-indigo-600 text-white";
  const inact = "px-2.5 py-1 rounded-lg text-xs font-semibold bg-white border border-slate-300 text-slate-700 hover:bg-slate-100";

  if (btnAll) btnAll.className = source === "all" ? act : inact;
  if (btnOff) btnOff.className = source === "officer_desk" ? act : inact;
  if (btnCit) btnCit.className = source === "citizen" ? act : inact;

  loadTokenHistory();
}

function onHistorySearch(val) {
  clearTimeout(historySearchTimer);
  historySearchTimer = setTimeout(() => {
    loadTokenHistory();
  }, 250);
}

async function loadTokenHistory() {
  if (!officerToken) return;

  const params = new URLSearchParams();
  if (historySourceFilter && historySourceFilter !== "all") {
    params.set("source_type", historySourceFilter);
  }

  const stSel = document.getElementById("historyStatusSelect");
  if (stSel && stSel.value) {
    params.set("status", stSel.value);
  }

  const sInp = document.getElementById("historySearchInput");
  if (sInp && sInp.value.trim()) {
    params.set("search", sInp.value.trim());
  }

  const qs = params.toString();
  const url = qs ? `/api/officer/tokens/history?${qs}` : "/api/officer/tokens/history";

  const res = await fetch(url, {
    headers: { "X-Officer-Token": officerToken },
  });
  if (res.status === 401) {
    officerLogout();
    return;
  }
  if (!res.ok) return;

  const data = await res.json();
  const stats = data.stats || {};
  const tokens = data.tokens || [];

  const tEl = document.getElementById("histTotalCount");
  const oEl = document.getElementById("histOfficerCount");
  const cEl = document.getElementById("histCitizenCount");
  const rEl = document.getElementById("histResolvedCount");

  if (tEl) tEl.textContent = stats.total ?? tokens.length;
  if (oEl) oEl.textContent = stats.officer_desk ?? 0;
  if (cEl) cEl.textContent = stats.citizen_submitted ?? 0;
  if (rEl) rEl.textContent = stats.resolved ?? 0;

  const container = document.getElementById("historyTokensList");
  if (!container) return;

  if (tokens.length === 0) {
    container.innerHTML = `<p class="text-xs text-slate-500 p-4 rounded-xl bg-slate-50 border border-slate-200">No token records found in history matching your criteria.</p>`;
    return;
  }

  container.innerHTML = tokens.map((t) => {
    const isOfficerDesk = t.source === "officer_desk";
    const originBadge = isOfficerDesk
      ? `<span class="px-2 py-0.5 rounded-full bg-indigo-100 text-indigo-800 font-extrabold text-[11px] border border-indigo-200">Admin/Officer Desk</span>`
      : `<span class="px-2 py-0.5 rounded-full bg-orange-100 text-orange-800 font-semibold text-[11px] border border-orange-200">Citizen Voice Portal</span>`;

    const statusBadge = t.status === "RESOLVED"
      ? `<span class="px-2 py-0.5 rounded font-bold bg-emerald-100 text-emerald-800 text-xs">RESOLVED</span>`
      : t.status === "PENDING_VERIFY"
        ? `<span class="px-2 py-0.5 rounded font-bold bg-amber-100 text-amber-900 text-xs">PENDING VERIFY</span>`
        : t.status === "IN_PROGRESS"
          ? `<span class="px-2 py-0.5 rounded font-bold bg-sky-100 text-sky-900 text-xs">IN PROGRESS</span>`
          : `<span class="px-2 py-0.5 rounded font-bold bg-slate-200 text-slate-800 text-xs">${escapeHtml(t.status)}</span>`;

    const auditCount = (t.audit_log || []).length;
    const dateFormatted = t.created_at ? new Date(t.created_at).toLocaleString() : "-";

    return `
      <div class="p-4 rounded-xl border border-slate-200 bg-white hover:border-indigo-300 transition space-y-2.5 shadow-sm">
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
          <div class="flex items-center gap-2">
            <span class="font-mono font-extrabold text-sm text-indigo-700">${escapeHtml(t.tracking_id)}</span>
            ${originBadge}
            <span class="text-xs text-slate-500">· Registered: ${escapeHtml(dateFormatted)}</span>
          </div>
          <div class="flex items-center gap-2">
            <span class="px-2 py-0.5 rounded text-xs font-bold ${t.urgency === "CRITICAL" ? "bg-red-600 text-white" : "bg-slate-100 text-slate-700"}">${escapeHtml(t.urgency)}</span>
            ${statusBadge}
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
          <div>
            <span class="text-slate-500">Complainant / Citizen:</span>
            <strong class="text-slate-900">${escapeHtml(t.citizen_name || "Walk-in Citizen")}</strong>
            ${t.citizen_phone ? `<span class="text-slate-500">(${escapeHtml(t.citizen_phone)})</span>` : ""}
            ${t.citizen_kyc_verified ? `<span class="ml-1 text-emerald-600 font-bold text-[10px]">✓ KYC</span>` : ""}
          </div>
          <div>
            <span class="text-slate-500">Location:</span>
            <strong class="text-slate-800">${escapeHtml(t.district)} · ${escapeHtml(t.ward)} · ${escapeHtml(t.department)}</strong>
          </div>
        </div>

        <div class="text-xs text-slate-800 bg-slate-50 p-2.5 rounded-lg border border-slate-100">
          <strong>Grievance:</strong> ${escapeHtml(t.english_translation || t.original_transcript)}
          ${t.landmark ? `<br><span class="text-slate-500">Landmark: ${escapeHtml(t.landmark)}</span>` : ""}
        </div>

        <div class="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
          <div class="text-slate-500 text-[11px]">
            Assigned: <strong>${escapeHtml(t.assigned_officer || "Unassigned")}</strong> · Audit entries: <strong>${auditCount}</strong>
          </div>
          <div class="flex items-center gap-2">
            <button type="button" onclick="showTokenHistoryModal('${escapeHtml(t.tracking_id)}')" class="px-3 py-1 rounded-lg bg-indigo-50 text-indigo-700 border border-indigo-200 text-xs font-bold hover:bg-indigo-100">
              📜 View Full Audit Trail
            </button>
            <a href="/api/tickets/${encodeURIComponent(t.tracking_id)}/pdf" target="_blank" class="px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold">
              PDF
            </a>
          </div>
        </div>
      </div>
    `;
  }).join("");
}

/* -------------------------------------------------------------
 * Token Timeline & Audit History Modal
 * ------------------------------------------------------------- */
async function showTokenHistoryModal(trackingId) {
  if (!officerToken) return;

  const modal = document.getElementById("tokenHistoryModal");
  const titleEl = document.getElementById("modalTokenTitle");
  const detailsEl = document.getElementById("modalTokenDetails");
  const eventsEl = document.getElementById("modalTimelineEvents");
  const pdfWrap = document.getElementById("modalPdfLinkWrap");

  titleEl.textContent = `Token: ${trackingId}`;
  detailsEl.innerHTML = "Loading token history...";
  eventsEl.innerHTML = "";
  modal.classList.remove("hidden");

  try {
    const res = await fetch(`/api/officer/tokens/${encodeURIComponent(trackingId)}/history`, {
      headers: { "X-Officer-Token": officerToken },
    });
    if (!res.ok) {
      detailsEl.innerHTML = `<span class="text-rose-600 font-semibold">Unable to load history for token ${escapeHtml(trackingId)}</span>`;
      return;
    }

    const data = await res.json();
    const t = data.ticket;
    const audit = data.audit_log || [];

    detailsEl.innerHTML = `
      <div class="grid grid-cols-2 gap-2">
        <div><strong>Status:</strong> <span class="font-bold text-indigo-700">${escapeHtml(t.status)}</span></div>
        <div><strong>Urgency:</strong> ${escapeHtml(t.urgency)}</div>
        <div><strong>Sector:</strong> ${escapeHtml(t.department)} (${escapeHtml(t.ward)})</div>
        <div><strong>District:</strong> ${escapeHtml(t.district)}</div>
        <div><strong>Complainant:</strong> ${escapeHtml(t.citizen_name || "Citizen")}</div>
        <div><strong>Assigned:</strong> ${escapeHtml(t.assigned_officer || "Unassigned")}</div>
      </div>
      <div class="pt-2 border-t border-slate-200 mt-2 text-slate-700">
        <strong>Description:</strong> ${escapeHtml(t.english_translation || t.original_transcript)}
      </div>
    `;

    if (audit.length === 0) {
      eventsEl.innerHTML = `<p class="text-xs text-slate-400">No audit log entries recorded yet.</p>`;
    } else {
      eventsEl.innerHTML = audit.map((e, idx) => {
        const timeStr = e.ts ? new Date(e.ts).toLocaleString() : `Step #${idx + 1}`;
        return `
          <div class="relative pl-2 pb-2">
            <div class="absolute -left-[23px] top-1 w-3 h-3 rounded-full bg-indigo-600 border-2 border-white"></div>
            <div class="text-[11px] text-slate-400 font-semibold">${escapeHtml(timeStr)} · <strong class="text-slate-800">${escapeHtml(e.actor || "System")}</strong></div>
            <div class="text-xs font-semibold text-slate-900 mt-0.5">${escapeHtml(e.action || "Status update")}</div>
            ${e.notes ? `<div class="text-[11px] text-slate-500 italic mt-0.5">${escapeHtml(e.notes)}</div>` : ""}
          </div>
        `;
      }).join("");
    }

    pdfWrap.innerHTML = `
      <a href="/api/tickets/${encodeURIComponent(trackingId)}/pdf" target="_blank" class="px-3 py-1.5 rounded-xl bg-indigo-50 text-indigo-700 border border-indigo-200 text-xs font-bold hover:bg-indigo-100">
        Download PDF Receipt
      </a>
    `;
  } catch (err) {
    detailsEl.innerHTML = `<span class="text-rose-600 font-semibold">Error: ${escapeHtml(err.message)}</span>`;
  }
}

function closeTokenModal() {
  const modal = document.getElementById("tokenHistoryModal");
  if (modal) modal.classList.add("hidden");
}


/* =============================================================
 * ADMIN TOKEN DASHBOARD — Tab 4
 * Shows all tokens raised by the admin/officer desk with
 * status tracking, filtering, and history.
 * ============================================================= */

let adminTokensCache = [];
let adminCurrentFilter = "";
let adminSearchQuery = "";

async function loadAdminDashboard() {
  if (!officerToken) return;
  const listEl = document.getElementById("adminTokenList");
  if (listEl) listEl.innerHTML = '<div class="text-center text-sm text-slate-400 py-4">Loading admin tokens…</div>';

  try {
    // Fetch all tickets visible to this officer, then filter to officer_desk source
    const res = await fetch("/api/officer/tickets", {
      headers: { "X-Officer-Token": officerToken }
    });
    if (!res.ok) throw new Error("Failed to load");
    const data = await res.json();
    const allTickets = data.tickets || data.complaints || data || [];

    // Show ALL tickets in admin dashboard for complete overview
    adminTokensCache = allTickets;

    updateAdminKpis();
    renderAdminTokens();
  } catch (err) {
    if (listEl) listEl.innerHTML = `<div class="text-center text-rose-500 py-4 font-semibold">Error: ${err.message}</div>`;
  }
}

function updateAdminKpis() {
  const tokens = adminTokensCache;
  const setEl = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
  };

  setEl("adminTotalCount", tokens.length);
  setEl("adminSubmittedCount", tokens.filter(t => t.status === "SUBMITTED").length);
  setEl("adminInProgressCount", tokens.filter(t => t.status === "IN_PROGRESS").length);
  setEl("adminPendingCount", tokens.filter(t => t.status === "PENDING_VERIFY").length);
  setEl("adminResolvedCount", tokens.filter(t => t.status === "RESOLVED").length);
  setEl("adminReopenedCount", tokens.filter(t => t.status === "REOPENED" || t.status === "ESCALATED").length);
}

function setAdminFilter(status) {
  adminCurrentFilter = status;
  // Update pill styles
  document.querySelectorAll(".admin-filter-pill").forEach(btn => {
    const isActive = btn.getAttribute("data-filter") === status;
    btn.className = isActive
      ? "admin-filter-pill px-2.5 py-1 rounded-lg text-xs font-bold bg-violet-600 text-white"
      : "admin-filter-pill px-2.5 py-1 rounded-lg text-xs font-semibold bg-white border border-slate-300 text-slate-700 hover:bg-slate-100";
  });
  renderAdminTokens();
}

function onAdminSearch(query) {
  adminSearchQuery = query.toLowerCase().trim();
  renderAdminTokens();
}

function renderAdminTokens() {
  const listEl = document.getElementById("adminTokenList");
  if (!listEl) return;

  let filtered = adminTokensCache;

  // Apply status filter
  if (adminCurrentFilter) {
    filtered = filtered.filter(t => t.status === adminCurrentFilter);
  }

  // Apply search
  if (adminSearchQuery) {
    filtered = filtered.filter(t => {
      const haystack = [
        t.tracking_id, t.citizen_name, t.ward, t.department,
        t.district, t.english_translation, t.original_transcript, t.source
      ].filter(Boolean).join(" ").toLowerCase();
      return haystack.includes(adminSearchQuery);
    });
  }

  if (filtered.length === 0) {
    listEl.innerHTML = '<div class="text-center text-sm text-slate-400 py-8">No tokens match the current filter.</div>';
    return;
  }

  listEl.innerHTML = filtered.map(t => {
    const statusColors = {
      SUBMITTED: "bg-amber-100 text-amber-800 border-amber-300",
      IN_PROGRESS: "bg-blue-100 text-blue-800 border-blue-300",
      PENDING_VERIFY: "bg-orange-100 text-orange-800 border-orange-300",
      RESOLVED: "bg-emerald-100 text-emerald-800 border-emerald-300",
      REOPENED: "bg-rose-100 text-rose-800 border-rose-300",
      ESCALATED: "bg-rose-100 text-rose-800 border-rose-300"
    };
    const severityColors = {
      LOW: "bg-slate-100 text-slate-700",
      MEDIUM: "bg-yellow-100 text-yellow-800",
      HIGH: "bg-orange-100 text-orange-800",
      CRITICAL: "bg-rose-100 text-rose-800"
    };
    const stColor = statusColors[t.status] || "bg-slate-100 text-slate-700";
    const sevColor = severityColors[(t.urgency || "").toUpperCase()] || "bg-slate-100 text-slate-700";

    // Build the 4-stage progress bar
    const stages = ["SUBMITTED", "IN_PROGRESS", "PENDING_VERIFY", "RESOLVED"];
    const stageLabels = ["1. Raised", "2. Work Started", "3. Finished - Verify", "4. Completed"];
    const currentIdx = stages.indexOf(t.status);
    const stageHtml = stages.map((s, i) => {
      const isReached = i <= currentIdx;
      const cls = isReached
        ? "flex-1 text-center py-1.5 rounded-lg text-[11px] font-semibold bg-emerald-500 text-white"
        : "flex-1 text-center py-1.5 rounded-lg text-[11px] font-semibold bg-slate-100 text-slate-500";
      return `<div class="${cls}">${stageLabels[i]}</div>`;
    }).join("");

    return `
      <div class="p-4 rounded-xl border border-slate-200 bg-white hover:shadow-sm transition space-y-2.5">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <span class="font-bold text-sm text-slate-900">${escapeHtml(t.tracking_id || "—")}</span>
            <span class="text-xs text-slate-500">${escapeHtml(t.district || "")} · ${escapeHtml(t.ward || "")} · ${escapeHtml(t.department || "")}</span>
          </div>
          <div class="flex items-center gap-1.5">
            <span class="px-2 py-0.5 rounded-full text-[11px] font-bold ${sevColor}">${escapeHtml((t.urgency || "MEDIUM").toUpperCase())}</span>
            <span class="px-2 py-0.5 rounded-full text-[11px] font-bold border ${stColor}">${escapeHtml(t.status || "SUBMITTED")}</span>
          </div>
        </div>
        <div class="text-xs text-slate-700">${escapeHtml(t.english_translation || t.original_transcript || "No description")}</div>
        <div class="text-[11px] text-slate-500">
          Submitted by: <strong>${escapeHtml(t.citizen_name || "Unknown")}</strong>
          ${t.source ? ' · Source: <span class="font-medium">' + escapeHtml(t.source) + '</span>' : ''}
          ${t.created_at ? ' · ' + new Date(t.created_at).toLocaleDateString() : ''}
        </div>
        <div class="flex gap-1">${stageHtml}</div>
        <div class="flex items-center gap-2 pt-1">
          <button onclick="showTokenTimeline('${escapeHtml(t.tracking_id)}')" class="px-2.5 py-1 rounded-lg bg-slate-100 text-xs font-semibold hover:bg-slate-200">View Timeline</button>
          <a href="/api/tickets/${encodeURIComponent(t.tracking_id)}/pdf" target="_blank" class="px-2.5 py-1 rounded-lg bg-indigo-50 text-indigo-700 border border-indigo-200 text-xs font-semibold hover:bg-indigo-100">PDF</a>
        </div>
      </div>`;
  }).join("");
}

