/* Dedicated Citizen "My Complaints, Live Stage & Civic Credit" Page */

const CITIZEN_TOKEN_KEY = "janvaani_citizen_token";
let mcPollTimer = null;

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
  loadMyComplaints();
  mcPollTimer = setInterval(loadMyComplaints, 5000);
});

async function loadMyComplaints() {
  const token = localStorage.getItem(CITIZEN_TOKEN_KEY);
  if (!token) {
    showAuthRequired();
    return;
  }

  try {
    const res = await fetch("/api/auth/citizen/me", {
      headers: { "X-Citizen-Token": token },
    });
    if (!res.ok) {
      if (res.status === 401) {
        localStorage.removeItem(CITIZEN_TOKEN_KEY);
      }
      showAuthRequired();
      return;
    }
    const data = await res.json();
    renderDashboard(data);
  } catch (err) {
    console.error("Failed to refresh complaints:", err);
  }
}

function showAuthRequired() {
  document.getElementById("mcAuthRequired").classList.remove("hidden");
  document.getElementById("mcDashboard").classList.add("hidden");
  document.getElementById("mcCitizenBadge").classList.add("hidden");
}

function renderDashboard(data) {
  document.getElementById("mcAuthRequired").classList.add("hidden");
  document.getElementById("mcDashboard").classList.remove("hidden");

  const citizen = data.citizen || {};
  const tickets = data.my_tickets || [];
  const credit = data.civic_credit || {};

  const displayName = citizen.full_name || citizen.user_id || citizen.phone || citizen.google_email || "Citizen";
  const badge = document.getElementById("mcCitizenBadge");
  badge.textContent = `${displayName} · ${citizen.district || "District"}`;
  badge.classList.remove("hidden");

  document.getElementById("mcName").textContent = displayName;
  const contactParts = [];
  if (citizen.user_id) contactParts.push(`ID: @${citizen.user_id}`);
  if (citizen.phone) contactParts.push(citizen.phone);
  if (citizen.google_email) contactParts.push(citizen.google_email);
  document.getElementById("mcContact").textContent = contactParts.join(" · ") || "Verified Citizen";
  document.getElementById("mcDistrict").textContent = citizen.district || "—";

  const kycBadge = document.getElementById("mcKycBadge");
  if (citizen.kyc_verified) {
    kycBadge.textContent = `KYC Verified (****${citizen.kyc_last4 || ""})`;
    kycBadge.className = "px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800";
  } else {
    kycBadge.textContent = "Phone / Google Verified";
    kycBadge.className = "px-2.5 py-1 rounded-full text-xs font-bold bg-amber-50 text-amber-700";
  }

  const nowStr = new Date().toLocaleTimeString();
  document.getElementById("mcLastSync").textContent = `Live sync: ${nowStr}`;

  // Civic Credit Score & Badge Tier
  document.getElementById("mcTotalPoints").textContent = credit.total_points ?? 0;
  const tier = credit.badge_tier || "Bronze";
  const tierEl = document.getElementById("mcBadgeTier");
  tierEl.textContent = tier;
  if (tier.toLowerCase().includes("gold")) {
    tierEl.className = "inline-block mt-1 px-3 py-1 rounded-full text-xs font-extrabold bg-amber-400 text-slate-900";
  } else if (tier.toLowerCase().includes("silver")) {
    tierEl.className = "inline-block mt-1 px-3 py-1 rounded-full text-xs font-extrabold bg-slate-200 text-slate-900";
  } else {
    tierEl.className = "inline-block mt-1 px-3 py-1 rounded-full text-xs font-extrabold bg-orange-300 text-slate-900";
  }

  const counts = credit.stage_counts || credit.counts || {};
  const fallbackCounts = computeStageCounts(tickets);
  document.getElementById("mcCountSubmitted").textContent = counts.SUBMITTED ?? counts.submitted ?? fallbackCounts.SUBMITTED;
  document.getElementById("mcCountInProgress").textContent = counts.IN_PROGRESS ?? counts.in_progress ?? fallbackCounts.IN_PROGRESS;
  document.getElementById("mcCountPendingVerify").textContent = counts.PENDING_VERIFY ?? counts.pending_verify ?? fallbackCounts.PENDING_VERIFY;
  document.getElementById("mcCountResolved").textContent = counts.RESOLVED ?? counts.resolved ?? fallbackCounts.RESOLVED;

  renderTicketsList(tickets);
}

function computeStageCounts(tickets) {
  const counts = { SUBMITTED: 0, IN_PROGRESS: 0, PENDING_VERIFY: 0, RESOLVED: 0 };
  for (const t of tickets) {
    if (counts[t.status] !== undefined) counts[t.status] += 1;
  }
  return counts;
}

function getStageIndex(status) {
  switch (status) {
    case "SUBMITTED":
      return 1;
    case "IN_PROGRESS":
    case "REOPENED_DISPUTE":
    case "ESCALATED_NODAL":
      return 2;
    case "PENDING_VERIFY":
      return 3;
    case "RESOLVED":
      return 4;
    default:
      return 1;
  }
}

function renderStageBar(status) {
  const activeStage = getStageIndex(status);
  const stages = [
    { num: 1, label: "1. Raised (SUBMITTED)" },
    { num: 2, label: "2. Work Started (IN_PROGRESS)" },
    { num: 3, label: "3. Finished - Verify (PENDING_VERIFY)" },
    { num: 4, label: "4. Completed (RESOLVED)" },
  ];

  return `
    <div class="grid grid-cols-2 md:grid-cols-4 gap-2 pt-2">
      ${stages.map((s) => {
        let cls = "bg-slate-100 text-slate-500 border-slate-200";
        if (s.num < activeStage || (s.num === 4 && activeStage === 4)) {
          cls = "bg-emerald-100 text-emerald-800 border-emerald-300 font-bold";
        } else if (s.num === activeStage) {
          if (status === "PENDING_VERIFY") {
            cls = "bg-amber-100 text-amber-900 border-amber-400 font-bold ring-2 ring-amber-300";
          } else if (status === "REOPENED_DISPUTE" || status === "ESCALATED_NODAL") {
            cls = "bg-rose-100 text-rose-800 border-rose-300 font-bold";
          } else {
            cls = "bg-indigo-600 text-white border-indigo-600 font-bold";
          }
        }
        return `<div class="px-2.5 py-2 rounded-xl border text-[11px] text-center ${cls}">${s.label}</div>`;
      }).join("")}
    </div>
  `;
}

function renderTicketsList(tickets) {
  const container = document.getElementById("mcTicketsContainer");
  if (!tickets || tickets.length === 0) {
    container.innerHTML = `
      <div class="bg-white p-8 rounded-3xl border border-slate-200 text-center space-y-3">
        <p class="text-sm text-slate-600">You have not raised any complaints yet.</p>
        <a href="/" class="inline-block px-4 py-2 rounded-xl bg-orange-500 text-white text-xs font-bold hover:bg-orange-600">
          Raise Your First Complaint
        </a>
      </div>
    `;
    return;
  }

  container.innerHTML = tickets.map((t) => {
    const isPendingVerify = t.status === "PENDING_VERIFY";
    const isDisputed = t.status === "REOPENED_DISPUTE" || t.status === "ESCALATED_NODAL";
    const urgencyCls = t.urgency === "CRITICAL"
      ? "bg-red-600 text-white"
      : t.urgency === "HIGH"
        ? "bg-orange-100 text-orange-800"
        : "bg-slate-100 text-slate-700";

    const statusBadgeCls = t.status === "RESOLVED"
      ? "bg-emerald-100 text-emerald-800"
      : isPendingVerify
        ? "bg-amber-100 text-amber-900"
        : isDisputed
          ? "bg-rose-100 text-rose-800"
          : "bg-indigo-100 text-indigo-800";

    const verifyButtons = isPendingVerify
      ? `
        <div class="flex flex-wrap items-center gap-2 pt-2 border-t border-amber-200 bg-amber-50 p-3 rounded-2xl">
          <span class="text-xs font-bold text-amber-900 mr-auto">Officer marked this work finished. Please verify:</span>
          <button onclick="verifyComplaint('${escapeHtml(t.tracking_id)}', true)"
            class="px-3.5 py-1.5 rounded-xl bg-emerald-600 text-white text-xs font-bold hover:bg-emerald-700">
            Confirm Fixed
          </button>
          <button onclick="verifyComplaint('${escapeHtml(t.tracking_id)}', false)"
            class="px-3.5 py-1.5 rounded-xl bg-rose-600 text-white text-xs font-bold hover:bg-rose-700">
            Dispute
          </button>
        </div>
      `
      : "";

    return `
      <article class="bg-white p-5 rounded-3xl shadow-sm border border-slate-200 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex flex-wrap items-center gap-2">
            <span class="font-extrabold text-sm text-slate-900">${escapeHtml(t.tracking_id)}</span>
            <span class="text-xs text-slate-500">${escapeHtml(t.district)} · ${escapeHtml(t.ward || "Ward N/A")} · ${escapeHtml(t.department)}</span>
          </div>
          <div class="flex flex-wrap items-center gap-1.5 text-xs">
            <span class="px-2.5 py-0.5 rounded-full font-bold ${urgencyCls}">${escapeHtml(t.urgency || "NORMAL")}</span>
            <span class="px-2.5 py-0.5 rounded-full font-bold ${statusBadgeCls}">${escapeHtml(t.status)}</span>
          </div>
        </div>

        <div class="text-sm text-slate-800 font-medium">${escapeHtml(t.english_translation || t.cleaned_transcript || "")}</div>
        ${t.cleaned_transcript && t.cleaned_transcript !== t.english_translation
          ? `<div class="text-xs text-slate-500">Original: ${escapeHtml(t.cleaned_transcript)}</div>`
          : ""}

        ${renderStageBar(t.status)}

        <div class="flex flex-wrap items-center justify-between gap-2 pt-2 text-xs text-slate-600">
          <div class="space-y-0.5">
            <div>Officer: <strong class="text-slate-900">${escapeHtml(t.assigned_officer || "Pending Assignment")}</strong></div>
            ${t.officer_notes ? `<div>Officer Notes: <span class="text-slate-800">${escapeHtml(t.officer_notes)}</span></div>` : ""}
          </div>
          <a href="/api/tickets/${encodeURIComponent(t.tracking_id)}/pdf" target="_blank"
            class="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-800 font-semibold">
            Bilingual PDF
          </a>
        </div>

        ${verifyButtons}
      </article>
    `;
  }).join("");
}

async function verifyComplaint(trackingId, confirmed) {
  const token = localStorage.getItem(CITIZEN_TOKEN_KEY);
  const headers = { "Content-Type": "application/json" };
  if (token) headers["X-Citizen-Token"] = token;

  const res = await fetch(`/api/tickets/${encodeURIComponent(trackingId)}/verify`, {
    method: "POST",
    headers,
    body: JSON.stringify({
      confirmed,
      feedback_text: confirmed ? "Fixed" : "Still unresolved",
    }),
  });
  if (res.ok) {
    await loadMyComplaints();
  } else {
    const err = await res.json().catch(() => ({}));
    alert(err.detail || "Unable to submit verification");
  }
}
