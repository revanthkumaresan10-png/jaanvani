/* JanVaani Citizen Voice Portal Logic */

let sessionId = `sess_${Math.random().toString(36).slice(2, 10)}`;
let citizenToken = localStorage.getItem("janvaani_citizen_token") || null;
let currentCitizen = null;
let currentTrackingId = null;
let preferredRegLang = localStorage.getItem("janvaani_pref_lang") || "";
let isRecording = false;
let mediaRecorder = null;
let audioChunks = [];
let browserTranscript = "";
let recognition = null;
let wisprTimer = null;
let animFrameId = null;
let audioCtx = null;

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
  loadHealth();
  setupWisprAutoSubmit();
  if (citizenToken) refreshMyDashboard();
  setInterval(() => {
    if (citizenToken) refreshMyDashboard();
  }, 8000);
});

function switchAuthTab(tab) {
  const paneCitizen = document.getElementById("authPaneCitizen");
  const paneAdmin = document.getElementById("authPaneAdmin");
  const btnCitizen = document.getElementById("tabBtnCitizen");
  const btnAdmin = document.getElementById("tabBtnAdmin");

  if (tab === "citizen") {
    if (paneCitizen) paneCitizen.classList.remove("hidden");
    if (paneAdmin) paneAdmin.classList.add("hidden");
    if (btnCitizen) {
      btnCitizen.classList.add("bg-white", "text-slate-900", "shadow-sm");
      btnCitizen.classList.remove("text-slate-600");
    }
    if (btnAdmin) {
      btnAdmin.classList.remove("bg-white", "text-slate-900", "shadow-sm");
      btnAdmin.classList.add("text-slate-600");
    }
  } else {
    if (paneCitizen) paneCitizen.classList.add("hidden");
    if (paneAdmin) paneAdmin.classList.remove("hidden");
    if (btnAdmin) {
      btnAdmin.classList.add("bg-white", "text-slate-900", "shadow-sm");
      btnAdmin.classList.remove("text-slate-600");
    }
    if (btnCitizen) {
      btnCitizen.classList.remove("bg-white", "text-slate-900", "shadow-sm");
      btnCitizen.classList.add("text-slate-600");
    }
  }
}

function onDistrictAdminSelect() {
  const sel = document.getElementById("adminDistrictSelect");
  const idInput = document.getElementById("adminOfficerId");
  const pwInput = document.getElementById("adminPassword");
  if (!sel || !idInput) return;
  const dist = sel.value;
  if (dist === "ALL") {
    idInput.value = "admin";
    if (pwInput) pwInput.value = "admin123";
  } else {
    idInput.value = `${dist.toLowerCase().replace(/\s+/g, "_")}_off`;
    if (pwInput) pwInput.value = "demo123";
  }
}

async function submitDistrictAdminLogin() {
  const errEl = document.getElementById("adminLoginErr");
  if (errEl) errEl.classList.add("hidden");
  const officer_id = (document.getElementById("adminOfficerId")?.value || "coimbatore_off").trim();
  const password = (document.getElementById("adminPassword")?.value || "demo123").trim();

  try {
    const res = await fetch("/api/auth/officer/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ officer_id, password }),
    });
    const data = await res.json();
    if (!res.ok) {
      if (errEl) {
        errEl.textContent = data.detail || "Invalid Officer credentials.";
        errEl.classList.remove("hidden");
      }
      return;
    }
    localStorage.setItem("janvaani_officer_token", data.officer_token);
    if (data.officer) {
      localStorage.setItem("janvaani_officer_data", JSON.stringify(data.officer));
    }
    window.location.href = "/officer";
  } catch (err) {
    if (errEl) {
      errEl.textContent = "Network error. Please try again.";
      errEl.classList.remove("hidden");
    }
  }
}

function quickAdminLogin(officerId, password) {
  const idInput = document.getElementById("adminOfficerId");
  const pwInput = document.getElementById("adminPassword");
  if (idInput) idInput.value = officerId;
  if (pwInput) pwInput.value = password;
  submitDistrictAdminLogin();
}

function setPreferredRegLang(lang) {
  preferredRegLang = lang;
  localStorage.setItem("janvaani_pref_lang", lang);
  document.querySelectorAll("[data-reg-lang]").forEach((btn) => {
    const active = btn.getAttribute("data-reg-lang") === lang;
    btn.className = active
      ? "px-3 py-1.5 rounded-lg text-xs font-bold bg-orange-100 text-orange-800 border-2 border-orange-400"
      : "px-2.5 py-1.5 rounded-lg text-xs font-medium bg-slate-100 text-slate-700 border border-slate-200 hover:bg-slate-200";
  });
}

function toggleCitizenSignIn() {
  const box = document.getElementById("citizenExistingLoginBox");
  if (box) {
    box.classList.toggle("hidden");
  }
}

async function registerCitizenAccount() {
  const errEl = document.getElementById("regErr");
  if (errEl) errEl.classList.add("hidden");
  const full_name = (document.getElementById("regName")?.value || "").trim() || "Citizen User";
  let phone = (document.getElementById("authPhone")?.value || "").trim();
  if (!phone) phone = "+919876543210";
  const district = document.getElementById("authDistrict")?.value || "Coimbatore";
  let user_id = (document.getElementById("regUserId")?.value || "").trim();
  let password = (document.getElementById("regPassword")?.value || "").trim();

  if (!user_id) {
    const cleanDigits = phone.replace(/\D/g, "").slice(-4) || "2026";
    user_id = `citizen_${cleanDigits}`;
  }
  if (!password) {
    password = "demo123";
  }

  const res = await fetch("/api/auth/citizen/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id, password, phone, full_name, district }),
  });
  let data = await res.json();
  if (!res.ok) {
    // If already registered, attempt auto-login
    const resLog = await fetch("/api/auth/citizen/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id, password }),
    });
    if (resLog.ok) {
      data = await resLog.json();
    } else {
      if (errEl) {
        errEl.textContent = data.detail || "Registration failed. Please check credentials or sign in.";
        errEl.classList.remove("hidden");
      }
      return;
    }
  }
  onCitizenSignedIn(data.session_token, data.citizen, [], null);
  await refreshMyDashboard();
  if (preferredRegLang) {
    await selectLanguage(preferredRegLang);
  }
}

async function loginCitizenAccount() {
  const errEl = document.getElementById("regErr");
  if (errEl) errEl.classList.add("hidden");
  let user_id = (document.getElementById("regUserId")?.value || "").trim();
  const password = (document.getElementById("regPassword")?.value || "demo123").trim();
  const phone = (document.getElementById("authPhone")?.value || "").trim();
  if (!user_id && phone) {
    user_id = phone;
  }
  const res = await fetch("/api/auth/citizen/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id, password }),
  });
  const data = await res.json();
  if (!res.ok) {
    if (errEl) {
      errEl.textContent = data.detail || "Invalid User ID or Password";
      errEl.classList.remove("hidden");
    }
    return;
  }
  onCitizenSignedIn(data.session_token, data.citizen, [], null);
  await refreshMyDashboard();
  if (preferredRegLang) {
    await selectLanguage(preferredRegLang);
  }
}

async function sendCitizenOtp() {
  const phone = document.getElementById("authPhone").value.trim();
  const district = document.getElementById("authDistrict").value;
  const res = await fetch("/api/auth/citizen/send-otp", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ phone, district }),
  });
  const data = await res.json();
  const hint = document.getElementById("otpHint");
  hint.textContent = data.message || "OTP sent";
  hint.classList.remove("hidden");
  document.getElementById("authOtpCode").value = data.demo_otp || "";
}

async function verifyCitizenOtp() {
  const phone = document.getElementById("authPhone").value.trim();
  const code = document.getElementById("authOtpCode").value.trim();
  const district = document.getElementById("authDistrict").value;
  const res = await fetch("/api/auth/citizen/verify-otp", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ phone, code, district }),
  });
  if (!res.ok) { alert("Invalid OTP"); return; }
  const data = await res.json();
  onCitizenSignedIn(data.session_token, data.citizen, [], null);
  await refreshMyDashboard();
  if (preferredRegLang) {
    await selectLanguage(preferredRegLang);
  }
}

async function googleCitizenLogin() {
  const email = document.getElementById("googleEmail").value.trim();
  const district = document.getElementById("authDistrict").value;
  const res = await fetch("/api/auth/citizen/google", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, full_name: email.split("@")[0], district }),
  });
  if (!res.ok) { alert("Google sign-in failed"); return; }
  const data = await res.json();
  onCitizenSignedIn(data.session_token, data.citizen, [], null);
  await refreshMyDashboard();
  if (preferredRegLang) {
    await selectLanguage(preferredRegLang);
  }
}

function onCitizenSignedIn(token, citizen, tickets, civicCredit = null) {
  citizenToken = token;
  currentCitizen = citizen;
  localStorage.setItem("janvaani_citizen_token", token);
  document.getElementById("citizenAuthGate").classList.add("hidden");
  document.getElementById("citizenTab").classList.remove("hidden");
  document.getElementById("citizenLogoutBtn").classList.remove("hidden");

  const displayName = citizen.full_name || citizen.user_id || citizen.phone || citizen.google_email || "Citizen";
  const badge = document.getElementById("citizenBadge");
  badge.classList.remove("hidden");
  badge.textContent = `${displayName} · ${citizen.district}`;

  document.getElementById("profileFullName").textContent = displayName;
  const identityParts = [];
  if (citizen.user_id) identityParts.push(`ID: @${citizen.user_id}`);
  if (citizen.phone) identityParts.push(citizen.phone);
  if (citizen.google_email) identityParts.push(citizen.google_email);
  document.getElementById("profileIdentity").textContent = identityParts.join(" · ") || "Verified Citizen";
  document.getElementById("profileDistrict").textContent = citizen.district || "—";
  document.getElementById("profileLastSync").textContent = `Live sync: ${new Date().toLocaleTimeString()}`;

  const kycBadge = document.getElementById("kycStatusBadge");
  if (citizen.kyc_verified) {
    kycBadge.textContent = `KYC Verified (****${citizen.kyc_last4 || ""})`;
    kycBadge.className = "px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800";
  } else {
    kycBadge.textContent = "Phone / Google Verified";
    kycBadge.className = "px-2.5 py-1 rounded-full text-xs font-bold bg-amber-50 text-amber-700";
  }

  const kycNameInput = document.getElementById("kycName");
  if (kycNameInput && !kycNameInput.value && citizen.full_name && citizen.full_name !== "Citizen User") {
    kycNameInput.value = citizen.full_name;
  }

  renderCivicCredit(civicCredit, tickets || []);
  renderMyTickets(tickets || []);
}

async function refreshMyDashboard() {
  if (!citizenToken) return;
  try {
    const res = await fetch("/api/auth/citizen/me", { headers: { "X-Citizen-Token": citizenToken } });
    if (!res.ok) {
      if (res.status === 401) citizenLogout();
      return;
    }
    const data = await res.json();
    onCitizenSignedIn(citizenToken, data.citizen, data.my_tickets || [], data.civic_credit || null);
  } catch (err) {
    console.error("Failed to refresh citizen dashboard", err);
  }
}

function computeStageCounts(tickets) {
  const counts = { SUBMITTED: 0, IN_PROGRESS: 0, PENDING_VERIFY: 0, RESOLVED: 0 };
  for (const t of tickets) {
    if (counts[t.status] !== undefined) counts[t.status] += 1;
  }
  return counts;
}

function renderCivicCredit(credit, tickets) {
  const counts = (credit && (credit.stage_counts || credit.counts)) || {};
  const fallback = computeStageCounts(tickets || []);
  const submitted = counts.SUBMITTED ?? counts.submitted ?? fallback.SUBMITTED;
  const inProgress = counts.IN_PROGRESS ?? counts.in_progress ?? fallback.IN_PROGRESS;
  const pendingVerify = counts.PENDING_VERIFY ?? counts.pending_verify ?? fallback.PENDING_VERIFY;
  const resolved = counts.RESOLVED ?? counts.resolved ?? fallback.RESOLVED;

  const kycBonus = credit?.kyc_bonus ?? (currentCitizen?.kyc_verified ? 50 : 0);
  const totalTickets = credit?.total_tickets ?? (tickets ? tickets.length : 0);
  const totalPoints = credit?.total_points ?? (totalTickets * 10 + resolved * 25 + kycBonus);
  const tier = credit?.badge_tier || (totalPoints >= 150 ? "Gold" : totalPoints >= 75 ? "Silver" : "Bronze");

  document.getElementById("creditTotalPoints").textContent = totalPoints;
  document.getElementById("creditKycBonus").textContent = kycBonus > 0 ? `+${kycBonus} KYC Bonus` : "Verify KYC for +50 pts";
  document.getElementById("creditTotalTickets").textContent = totalTickets;

  const tierEl = document.getElementById("creditBadgeTier");
  tierEl.textContent = tier;
  if (tier.toLowerCase().includes("gold")) {
    tierEl.className = "inline-block mt-1 px-3 py-1 rounded-full text-xs font-extrabold bg-amber-400 text-slate-900";
  } else if (tier.toLowerCase().includes("silver")) {
    tierEl.className = "inline-block mt-1 px-3 py-1 rounded-full text-xs font-extrabold bg-slate-200 text-slate-900";
  } else {
    tierEl.className = "inline-block mt-1 px-3 py-1 rounded-full text-xs font-extrabold bg-orange-300 text-slate-900";
  }

  document.getElementById("creditCountSubmitted").textContent = submitted;
  document.getElementById("creditCountInProgress").textContent = inProgress;
  document.getElementById("creditCountPendingVerify").textContent = pendingVerify;
  document.getElementById("creditCountResolved").textContent = resolved;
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
        return `<div class="px-2 py-1.5 rounded-xl border text-[11px] text-center ${cls}">${s.label}</div>`;
      }).join("")}
    </div>
  `;
}

function renderMyTickets(tickets) {
  const el = document.getElementById("myTicketsList");
  if (!tickets || tickets.length === 0) {
    el.innerHTML = `<div class="p-4 rounded-2xl bg-slate-50 border border-slate-200 text-slate-600">No complaints raised yet. Choose your language below to raise your first complaint.</div>`;
    return;
  }
  el.innerHTML = tickets.map((t) => {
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

    const verifyControls = isPendingVerify
      ? `
        <div class="flex flex-wrap items-center gap-2 pt-2 border-t border-amber-200 bg-amber-50 p-3 rounded-2xl">
          <span class="text-xs font-bold text-amber-900 mr-auto">Officer marked this work finished. Please verify:</span>
          <button onclick="citizenVerify(true, '${escapeHtml(t.tracking_id)}')"
            class="px-3.5 py-1.5 rounded-xl bg-emerald-600 text-white text-xs font-bold hover:bg-emerald-700">
            Confirm Fixed
          </button>
          <button onclick="citizenVerify(false, '${escapeHtml(t.tracking_id)}')"
            class="px-3.5 py-1.5 rounded-xl bg-rose-600 text-white text-xs font-bold hover:bg-rose-700">
            Dispute
          </button>
        </div>
      `
      : "";

    return `
      <article class="p-4 rounded-2xl border border-slate-200 bg-slate-50/70 space-y-2.5">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex flex-wrap items-center gap-2">
            <strong class="text-sm text-slate-900">${escapeHtml(t.tracking_id)}</strong>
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

        <div class="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs text-slate-600">
          <div class="space-y-0.5">
            <div>Officer: <strong class="text-slate-900">${escapeHtml(t.assigned_officer || "Pending Assignment")}</strong></div>
            ${t.officer_notes ? `<div>Officer Notes: <span class="text-slate-800">${escapeHtml(t.officer_notes)}</span></div>` : ""}
          </div>
          <a href="/api/tickets/${encodeURIComponent(t.tracking_id)}/pdf" target="_blank"
            class="px-3 py-1.5 rounded-xl bg-white border border-slate-300 hover:bg-slate-100 text-slate-800 font-semibold">
            Bilingual PDF
          </a>
        </div>

        ${verifyControls}
      </article>
    `;
  }).join("");
}

async function submitOptionalKyc() {
  const full_name = document.getElementById("kycName").value.trim();
  const aadhaar_last4 = document.getElementById("kycLast4").value.trim();
  if (!full_name || aadhaar_last4.length !== 4 || !/^\d{4}$/.test(aadhaar_last4)) {
    alert("Enter Full Name & 4 numeric digits");
    return;
  }
  const res = await fetch("/api/auth/citizen/kyc", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Citizen-Token": citizenToken },
    body: JSON.stringify({ full_name, aadhaar_last4 }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    alert(err.detail || "KYC verification failed");
    return;
  }
  document.getElementById("kycLast4").value = "";
  await refreshMyDashboard();
}

function citizenLogout() {
  citizenToken = null;
  currentCitizen = null;
  localStorage.removeItem("janvaani_citizen_token");
  document.getElementById("citizenAuthGate").classList.remove("hidden");
  document.getElementById("citizenTab").classList.add("hidden");
  document.getElementById("citizenLogoutBtn").classList.add("hidden");
  document.getElementById("citizenBadge").classList.add("hidden");
}

let lastReplyAudioBase64 = null;
let lastReplyAudioMime = null;
let lastReplyText = "";

async function quickDemoCitizenLogin(userId, password, district, name, phone) {
  try {
    const resReg = await fetch("/api/auth/citizen/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: userId, password, phone, full_name: name, district }),
    });
    let data;
    if (resReg.ok) {
      data = await resReg.json();
    } else {
      const resLog = await fetch("/api/auth/citizen/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: userId, password }),
      });
      data = await resLog.json();
    }
    if (data.session_token) {
      onCitizenSignedIn(data.session_token, data.citizen, [], null);
      await refreshMyDashboard();
      // Auto-trigger language selection modal view
      document.getElementById("languageGate").classList.remove("hidden");
      document.getElementById("citizenWorkspace").classList.add("hidden");
    }
  } catch (err) {
    console.error("Quick demo login failed", err);
  }
}

function replayLastAudio() {
  const audioEl = document.getElementById("replyAudio");
  if (lastReplyAudioBase64 && lastReplyAudioMime) {
    audioEl.src = `data:${lastReplyAudioMime};base64,${lastReplyAudioBase64}`;
    audioEl.classList.remove("hidden");
    audioEl.currentTime = 0;
    audioEl.play().catch(() => {});
  } else if (lastReplyText && "speechSynthesis" in window) {
    const utt = new SpeechSynthesisUtterance(lastReplyText);
    utt.rate = document.getElementById("slowTtsToggle").checked ? 0.85 : 1.0;
    window.speechSynthesis.speak(utt);
  }
}

function resetConversation() {
  sessionId = `sess_${Math.random().toString(36).slice(2, 10)}`;
  const streamEl = document.getElementById("chatStream");
  if (streamEl) streamEl.innerHTML = "";
  const lang = document.getElementById("langSelect").value || "ta";
  selectLanguage(lang);
}

function appendChatMessage(role, text, meta = {}, audioBase64 = null, audioMime = null, ticket = null) {
  const stream = document.getElementById("chatStream");
  if (!stream) return;

  const msgDiv = document.createElement("div");
  const isAi = role === "ai";
  msgDiv.className = isAi ? "flex items-start gap-3" : "flex items-start justify-end gap-3";

  let innerHtml = "";
  if (isAi) {
    innerHtml = `
      <div class="w-8 h-8 rounded-full bg-slate-900 text-orange-400 font-bold flex items-center justify-center shrink-0 text-xs shadow-sm">
        JV
      </div>
      <div class="space-y-2 max-w-[85%] md:max-w-[75%]">
        <div class="p-3.5 rounded-2xl rounded-tl-sm bg-white border border-slate-200 text-slate-800 shadow-sm leading-relaxed">
          <div class="text-[11px] font-bold text-orange-600 mb-1 flex items-center justify-between gap-2">
            <span>JanVaani Civic AI</span>
            ${audioBase64 ? `<button onclick="playBubbleAudio('${audioMime}', '${audioBase64}')" class="text-slate-500 hover:text-orange-600 font-semibold text-[11px] flex items-center gap-1">🔊 Listen</button>` : ""}
          </div>
          <div class="text-sm font-medium text-slate-900">${escapeHtml(text)}</div>
        </div>
        ${ticket ? renderChatTicketCard(ticket) : ""}
      </div>
    `;
  } else {
    innerHtml = `
      <div class="space-y-1 max-w-[85%] md:max-w-[75%] text-right">
        <div class="p-3.5 rounded-2xl rounded-tr-sm bg-orange-500 text-white shadow-sm leading-relaxed text-left">
          <div class="text-[10px] font-bold text-orange-100 uppercase mb-0.5">You (${meta.source || "Citizen Voice / Text"})</div>
          <div class="text-sm font-medium">${escapeHtml(text)}</div>
        </div>
      </div>
      <div class="w-8 h-8 rounded-full bg-orange-500 text-white font-bold flex items-center justify-center shrink-0 text-xs shadow-sm">
        You
      </div>
    `;
  }

  msgDiv.innerHTML = innerHtml;
  stream.appendChild(msgDiv);
  stream.scrollTop = stream.scrollHeight;
}

function playBubbleAudio(mime, b64) {
  const audioEl = document.getElementById("replyAudio");
  if (!audioEl) return;
  audioEl.src = `data:${mime};base64,${b64}`;
  audioEl.classList.remove("hidden");
  audioEl.currentTime = 0;
  audioEl.play().catch(() => {});
}

function renderChatTicketCard(t) {
  const urgencyCls = t.urgency === "CRITICAL"
    ? "bg-red-600 text-white"
    : t.urgency === "HIGH"
      ? "bg-orange-100 text-orange-800"
      : "bg-slate-100 text-slate-700";

  return `
    <div class="p-4 rounded-2xl bg-gradient-to-br from-indigo-950 via-slate-900 to-slate-800 text-white border border-indigo-500/30 shadow-md space-y-3 mt-2 text-left">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex items-center gap-2">
          <span class="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-ping"></span>
          <strong class="text-base font-extrabold text-orange-300">${escapeHtml(t.tracking_id)}</strong>
        </div>
        <div class="flex items-center gap-1.5 text-xs">
          <span class="px-2 py-0.5 rounded-full font-bold ${urgencyCls}">${escapeHtml(t.urgency || "NORMAL")}</span>
          <span class="px-2 py-0.5 rounded-full font-bold bg-amber-400 text-slate-950">${escapeHtml(t.status)}</span>
        </div>
      </div>

      <div class="text-xs space-y-1 text-slate-200">
        <div><strong>Department:</strong> ${escapeHtml(t.department)} (${escapeHtml(t.category || "General")})</div>
        <div><strong>Location:</strong> ${escapeHtml(t.district)} · ${escapeHtml(t.ward || "Ward N/A")}${t.landmark ? ` (near ${escapeHtml(t.landmark)})` : ""}</div>
        ${t.citizen_phone ? `<div><strong>Phone:</strong> ${escapeHtml(t.citizen_phone)}</div>` : ""}
        <div><strong>Statutory Public Fee:</strong> <span class="text-emerald-300 font-bold">Rs 0 (Free Service)</span></div>
      </div>

      <div class="pt-2 border-t border-white/10 flex flex-wrap items-center justify-between gap-2">
        <span class="text-[11px] text-emerald-300 font-medium">✓ Dispatched to District Officer Queue</span>
        <a href="/officer" target="_blank"
          class="px-3 py-1.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-white text-xs font-bold transition shadow flex items-center gap-1">
          Open District Officer Portal (/officer) →
        </a>
      </div>
    </div>
  `;
}

function updateSuggestions(lang, stage, missing = []) {
  const cont = document.getElementById("chatSuggestions");
  if (!cont) return;

  const code = (lang || "ta").substring(0, 2).toLowerCase();

  let pills = [];
  if (stage === "problem" || missing.includes("problem")) {
    if (code === "ta") {
      pills = [
        "எங்கள் பகுதியில் 3 நாட்களாக குடிநீர் விநியோகம் இல்லை",
        "தெரு விளக்கு எரியவில்லை, இருட்டாக உள்ளது",
        "சாலையில் பெரிய பள்ளம் உள்ளது, விபத்து அபாயம்",
        "குப்பை அள்ளப்படவில்லை, துர்நாற்றம் வீசுகிறது",
      ];
    } else if (code === "hi") {
      pills = [
        "हमारे इलाके में 3 दिनों से पीने का पानी नहीं आ रहा है",
        "स्ट्रीट लाइट खराब है, सड़क पर अंधेरा है",
        "सड़क पर बड़ा गड्ढा है, दुर्घटना का खतरा है",
        "कचरा नहीं उठाया गया है, बदबू आ रही है",
      ];
    } else if (code === "te") {
      pills = [
        "మా ప్రాంతంలో 3 రోజులుగా త్రాగునీరు రావడం లేదు",
        "వీధి దీపం వెలగడం లేదు, చీకటిగా ఉంది",
        "రోడ్డుపై పెద్ద గుంత ఉంది, ప్రమాదం జరిగే అవకాశం ఉంది",
        "చెత్త తీయలేదు, దుర్వాసన వస్తోంది",
      ];
    } else if (code === "kn") {
      pills = [
        "ನಮ್ಮ ಪ್ರದೇಶದಲ್ಲಿ 3 ದಿನಗಳಿಂದ ಕುಡಿಯುವ ನೀರು ಬರುತ್ತಿಲ್ಲ",
        "ಬೀದಿ ದೀಪ ಹಾಳಾಗಿದೆ, ಕತ್ತಲೆಯಾಗಿದೆ",
        "ರಸ್ತೆಯಲ್ಲಿ ದೊಡ್ಡ ಗುಂಡಿ ಬಿದ್ದಿದೆ, ಅಪಘಾತದ ಭಯವಿದೆ",
        "ಕಸ ವಿಲೇವಾರಿ ಆಗಿಲ್ಲ, ವಾಸನೆ ಬರುತ್ತಿದೆ",
      ];
    } else {
      pills = [
        "No drinking water supply in our street",
        "Street light broken and road is completely dark",
        "Deep pothole on main road causing accidents",
        "Garbage not cleared for several days",
      ];
    }
  } else if (stage === "when" || missing.includes("when_occurred")) {
    if (code === "ta") {
      pills = [
        "3 நாட்களாக பிரச்சனை உள்ளது, தண்ணீர் தேங்கியுள்ளது",
        "நேற்று முதல் குடிநீர் வரவில்லை",
        "1 வாரமாக தெரு விளக்கு பழுது",
      ];
    } else if (code === "hi") {
      pills = [
        "3 दिनों से समस्या है, पानी रुका हुआ है",
        "कल सुबह से पानी की सप्लाई बंद है",
        "1 हफ्ते से स्ट्रीट लाइट खराब है",
      ];
    } else if (code === "te") {
      pills = [
        "3 రోజులుగా సమస్య ఉంది, నీరు నిలిచిపోయింది",
        "నిన్నటి నుండి నీరు రావడం లేదు",
        "1 వారంగా వీధి దీపం పనిచేయడం లేదు",
      ];
    } else if (code === "kn") {
      pills = [
        "3 ದಿನಗಳಿಂದ ಸಮಸ್ಯೆ ಇದೆ, ನೀರು ಬರುತ್ತಿಲ್ಲ",
        "ನಿನ್ನೆಯಿಂದ ಪೂರೈಕೆ ಸ್ಥಗಿತಗೊಂಡಿದೆ",
        "1 ವಾರದಿಂದ ಬೀದಿ ದೀಪ ಹಾಳಾಗಿದೆ",
      ];
    } else {
      pills = [
        "Problem has been there for 3 days",
        "Started yesterday morning, no supply",
        "Broken for 1 week, urgent fix needed",
      ];
    }
  } else if (stage === "location" || missing.includes("ward") || missing.includes("landmark")) {
    if (code === "ta") {
      pills = [
        "வார்டு 12, அண்ணா நகர் பேருந்து நிலையம் அருகில், போன் 9876543210",
        "வார்டு 14, காந்தி சாலை பள்ளி அருகில், 9876543210",
        "வார்டு 7, அரசு மருத்துவமனை எதிரில், 9876543210",
      ];
    } else if (code === "hi") {
      pills = [
        "वार्ड 12, गांधी नगर स्कूल के पास, फोन 9876543210",
        "वार्ड 14, बस स्टैंड के सामने, फोन 9876543210",
        "वार्ड 7, सरकारी अस्पताल के सामने, फोन 9876543210",
      ];
    } else if (code === "te") {
      pills = [
        "వార్డు 12, గాంధీ నగర్ బడి దగ్గర, ఫోన్ 9876543210",
        "వార్డు 14, బస్ స్టాండ్ ఎదురుగా, ఫోన్ 9876543210",
        "వార్డు 7, ప్రభుత్వ ఆసుపత్రి దగ్గర, ఫోన్ 9876543210",
      ];
    } else if (code === "kn") {
      pills = [
        "ವಾರ್ಡ್ 12, ಗಾಂಧಿ ನಗರ ಶಾಲೆ ಬಳಿ, ಫೋನ್ 9876543210",
        "ವಾರ್ಡ್ 14, ಬಸ್ ನಿಲ್ದಾಣದ ಎದುರು, ಫೋನ್ 9876543210",
        "ವಾರ್ಡ್ 7, ಸರ್ಕಾರಿ ಆಸ್ಪತ್ರೆ ಹತ್ತಿರ, ಫೋನ್ 9876543210",
      ];
    } else {
      pills = [
        "Ward 12, near Anna Nagar bus stand, phone 9876543210",
        "Ward 14, Main Road near Gandhi school, 9876543210",
        "Ward 7, opposite Government Hospital, 9876543210",
      ];
    }
  } else {
    if (code === "ta") {
      pills = ["என் புகாரின் நிலவரம் என்ன (JV-2026)", "அதிகாரி சரிபார்த்ததை உறுதிசெய்"];
    } else if (code === "hi") {
      pills = ["मेरी शिकायत की स्थिति क्या है (JV-2026)", "अधिकारी का समाधान सत्यापित करें"];
    } else if (code === "te") {
      pills = ["నా ఫిర్యాదు స్థితి ఏమిటి (JV-2026)", "అధికారి పరిష్కారాన్ని ధృవీకరించండి"];
    } else if (code === "kn") {
      pills = ["ನನ್ನ ದೂರಿನ ಸ್ಥಿತಿ ಏನು (JV-2026)", "ಅಧಿಕಾರಿಯ ಪರಿಹಾರವನ್ನು ದೃಢೀಕರಿಸಿ"];
    } else {
      pills = ["Check status of my complaint", "Open District Officer portal"];
    }
  }

  cont.innerHTML = `<span class="text-slate-500 font-semibold mr-1">Quick Select:</span>` +
    pills.map((p) => `<button onclick="sendQuickReply('${escapeHtml(p)}')" class="px-2.5 py-1 rounded-lg bg-white hover:bg-orange-50 border border-slate-300 hover:border-orange-300 text-slate-800 text-xs transition">${escapeHtml(p)}</button>`).join("");
}

async function sendQuickReply(text) {
  await sendTextInteraction(text, "typed");
}

function setStepProgress(stepId) {
  const activeCls = "p-2 rounded-xl bg-orange-500 text-white";
  const doneCls = "p-2 rounded-xl bg-emerald-600 text-white";
  const idleCls = "p-2 rounded-xl bg-slate-100 text-slate-600";
  const steps = ["step1", "step2", "step3", "step4", "step5"];
  const targetIdx = steps.indexOf(stepId);
  steps.forEach((s, idx) => {
    const el = document.getElementById(s);
    if (!el) return;
    if (idx < targetIdx) el.className = doneCls;
    else if (idx === targetIdx) el.className = activeCls;
    else el.className = idleCls;
  });
}

function showLanguageGate() {
  document.getElementById("languageGate").classList.remove("hidden");
  document.getElementById("citizenWorkspace").classList.add("hidden");
}

const STEP_LABELS_BY_LANG = {
  ta: ["1. பிரச்சனை & துறை", "2. நாட்கள் & விவரம்", "3. முகவரி & போன்", "4. அதிகாரிக்கு அனுப்பு", "5. சரிபார்ப்பு"],
  en: ["1. Problem & Sector", "2. Days & Details", "3. Address & Phone", "4. Sent to Officer", "5. Verification"],
  hi: ["1. समस्या व विभाग", "2. दिन व विवरण", "3. पता व फोन", "4. अधिकारी को भेजा", "5. सत्यापन"],
  te: ["1. సమస్య & శాఖ", "2. రోజులు & వివరాలు", "3. చిరునామా & ఫోన్", "4. అధికారికి పంపబడింది", "5. ధృవీకరణ"],
  kn: ["1. ಸಮಸ್ಯೆ & ಇಲಾಖೆ", "2. ದಿನಗಳು & ವಿವರ", "3. ವಿಳಾಸ & ಫೋನ್", "4. ಅಧಿಕಾರಿಗೆ ರವಾನೆ", "5. ದೃಢೀಕರಣ"],
};

const QUICK_PRESETS_BY_LANG = {
  ta: [
    { label: "1. குடிநீர் பிரச்சனை", text: "எங்கள் பகுதியில் 3 நாட்களாக குடிநீர் விநியோகம் இல்லை", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
    { label: "2. வார்டு & தொலைபேசி", text: "வார்டு 12, காந்தி நகர் பள்ளி அருகில், போன் 9876543210", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
    { label: "3. அவசர மின் ஆபத்து", text: "வார்டு 7 மின்மாற்றியில் தீப்பொறி வருகிறது, பேருந்து நிலையம் அருகில், போன் 9876543210", cls: "bg-red-50 hover:bg-red-100 text-red-700" },
    { label: "4. புகார் நிலை", text: "என் புகார் JV-2026-4021 நிலவரம் என்ன", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
  ],
  en: [
    { label: "1. Water Supply Issue", text: "No drinking water supply in our street for 3 days", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
    { label: "2. Ward & Phone Details", text: "Ward 12, near Gandhi Nagar school, phone 9876543210", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
    { label: "3. Critical Electrical Hazard", text: "Ward 7 transformer sparking near Bus Stand, phone 9876543210", cls: "bg-red-50 hover:bg-red-100 text-red-700" },
    { label: "4. Ticket Status", text: "Check status of ticket JV-2026-4021", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
  ],
  hi: [
    { label: "1. पानी की समस्या", text: "हमारे इलाके में 4 दिनों से पीने का पानी नहीं आ रहा है", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
    { label: "2. वार्ड व फोन विवरण", text: "वार्ड 14, गांधी नगर स्कूल के पास, फोन 9876543210", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
    { label: "3. बिजली आपातकाल", text: "वार्ड 7 बस स्टैंड के पास ट्रांसफॉर्मर से चिंगारी निकल रही है, फोन 9876543210", cls: "bg-red-50 hover:bg-red-100 text-red-700" },
    { label: "4. शिकायत स्थिति", text: "मेरी शिकायत JV-2026-4021 की स्थिति क्या है", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
  ],
  te: [
    { label: "1. త్రాగునీటి సమస్య", text: "మా ప్రాంతంలో 3 రోజులుగా త్రాగునీరు రావడం లేదు", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
    { label: "2. వార్డు & ఫోన్ వివరాలు", text: "వార్డు 11, రైతు బజార్ దగ్గర, ఫోన్ 9848012345", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
    { label: "3. విద్యుత్ ప్రమాదం", text: "వార్డు 7 బస్ స్టాండ్ దగ్గర ట్రాన్స్‌ఫార్మర్ నుండి నిప్పురవ్వలు వస్తున్నాయి, ఫోన్ 9848012345", cls: "bg-red-50 hover:bg-red-100 text-red-700" },
    { label: "4. ఫిర్యాదు స్థితి", text: "నా ఫిర్యాదు JV-2026-4021 స్థితి ఏమిటి", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
  ],
  kn: [
    { label: "1. ಕುಡಿಯುವ ನೀರಿನ ಸಮಸ್ಯೆ", text: "ನಮ್ಮ ಪ್ರದೇಶದಲ್ಲಿ 3 ದಿನಗಳಿಂದ ಕುಡಿಯುವ ನೀರು ಬರುತ್ತಿಲ್ಲ", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
    { label: "2. ವಾರ್ಡ್ & ಫೋನ್ ವಿವರ", text: "ವಾರ್ಡ್ 9, ಬಸ್ ನಿಲ್ದಾಣದ ಬಳಿ, ಫೋನ್ 9448012345", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
    { label: "3. ವಿದ್ಯುತ್ ಅಪಾಯ", text: "ವಾರ್ಡ್ 7 ಟ್ರಾನ್ಸ್‌ಫಾರ್ಮರ್‌ನಲ್ಲಿ ಕಿಡಿ ಬರುತ್ತಿದೆ, ಫೋನ್ 9448012345", cls: "bg-red-50 hover:bg-red-100 text-red-700" },
    { label: "4. ದೂರಿನ ಸ್ಥಿತಿ", text: "ನನ್ನ ದೂರು JV-2026-4021 ಸ್ಥಿತಿ ಏನು", cls: "bg-slate-100 hover:bg-slate-200 text-slate-700" },
  ],
};

function updateLanguageWorkspaceChrome(lang) {
  const code = (lang || "en").substring(0, 2).toLowerCase();
  const labels = STEP_LABELS_BY_LANG[code] || STEP_LABELS_BY_LANG.en;
  ["step1", "step2", "step3", "step4", "step5"].forEach((id, i) => {
    const el = document.getElementById(id);
    if (el && labels[i]) el.textContent = labels[i];
  });
  const presetsEl = document.getElementById("quickPresetsRow");
  if (presetsEl) {
    const presets = QUICK_PRESETS_BY_LANG[code] || QUICK_PRESETS_BY_LANG.en;
    presetsEl.innerHTML = presets
      .map((p) => `<button onclick="runPreset('${escapeHtml(p.text)}')" class="text-xs px-2.5 py-1.5 rounded-lg ${p.cls}">${escapeHtml(p.label)}</button>`)
      .join("");
  }
}

async function selectLanguage(lang) {
  sessionId = `sess_${lang}_${Math.random().toString(36).slice(2, 9)}`;
  document.getElementById("langSelect").value = lang;
  document.getElementById("languageGate").classList.add("hidden");
  document.getElementById("citizenWorkspace").classList.remove("hidden");
  updateLanguageWorkspaceChrome(lang);

  try {
    const slow = document.getElementById("slowTtsToggle").checked;
    const res = await fetch(`/api/voice/greet?language=${encodeURIComponent(lang)}&slow_tts=${slow}`);
    const data = await res.json();

    lastReplyAudioBase64 = data.audio_base64;
    lastReplyAudioMime = data.audio_mime_type;
    lastReplyText = data.greeting_text;

    const replayBtn = document.getElementById("replayAudioBtn");
    if (replayBtn) replayBtn.classList.remove("hidden");

    // Populate Initial Conversational Greeting
    const chatStream = document.getElementById("chatStream");
    if (chatStream) {
      chatStream.innerHTML = "";
      appendChatMessage("ai", data.greeting_text, { provider: data.tts_provider }, data.audio_base64, data.audio_mime_type);
    }
    updateSuggestions(lang, "problem", ["problem"]);
    setStepProgress("step1");

    const replyBox = document.getElementById("replyBox");
    replyBox.classList.remove("hidden");
    document.getElementById("diffChips").classList.add("hidden");
    document.getElementById("replyText").textContent = data.greeting_text;
    document.getElementById("metaBadges").innerHTML = `<span class="px-2 py-0.5 rounded bg-white border">Language: ${lang.toUpperCase()}</span><span class="px-2 py-0.5 rounded bg-white border">TTS: ${data.tts_provider}</span>`;

    const audioEl = document.getElementById("replyAudio");
    if (data.audio_base64 && data.audio_mime_type) {
      audioEl.src = `data:${data.audio_mime_type};base64,${data.audio_base64}`;
      audioEl.classList.remove("hidden");
      audioEl.play().catch(() => {});
    } else if ("speechSynthesis" in window) {
      const utt = new SpeechSynthesisUtterance(data.greeting_text);
      const bcpMap = { ta: "ta-IN", en: "en-IN", hi: "hi-IN", te: "te-IN", kn: "kn-IN" };
      utt.lang = bcpMap[lang] || "en-IN";
      utt.rate = slow ? 0.85 : 1.0;
      window.speechSynthesis.speak(utt);
    }
  } catch (err) {
    console.error("Greeting failed", err);
  }
}

async function loadHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    const bar = document.getElementById("providerBar");
    if (bar) {
      const pills = Object.entries(data.providers || {}).map(([k, v]) => {
        const isMissing = String(v).includes("key not set");
        const cls = isMissing ? "bg-slate-700 text-amber-300" : "bg-emerald-900 text-emerald-200";
        return `<span class="px-2 py-0.5 rounded ${cls}">${k}: ${v}</span>`;
      });
      bar.innerHTML = `<span class="font-semibold text-white">Mode: ${data.zero_key_mode ? "Zero-Key Demo Ready" : "Live AI"}</span>` + pills.join("");
    }
  } catch (err) {
    console.error("Health check failed", err);
  }
}

function setupWisprAutoSubmit() {
  const input = document.getElementById("wisprInput");
  input.addEventListener("input", () => {
    clearTimeout(wisprTimer);
    if (input.value.trim().length > 4) {
      wisprTimer = setTimeout(() => submitWisprText(), 1200);
    }
  });
}

async function submitWisprText() {
  clearTimeout(wisprTimer);
  const input = document.getElementById("wisprInput");
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  await sendTextInteraction(text, "wispr_flow");
}

async function runPreset(text) {
  await sendTextInteraction(text, "typed");
}

async function sendTextInteraction(text, source) {
  appendChatMessage("user", text, { source });
  const payload = {
    text,
    session_id: sessionId,
    language: document.getElementById("langSelect").value,
    source,
    ephemeral_mode: document.getElementById("ephemeralToggle").checked,
    slow_tts: document.getElementById("slowTtsToggle").checked,
    guided_flow: true,
  };
  const headers = { "Content-Type": "application/json" };
  if (citizenToken) headers["X-Citizen-Token"] = citizenToken;
  const res = await fetch("/api/text/interact", {
    method: "POST",
    headers,
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  renderInteractionResult(data);
  if (data.tracking_id && citizenToken) refreshMyDashboard();
}

function onPhotoSelected() {
  const inp = document.getElementById("photoInput");
  document.getElementById("photoName").textContent = inp.files[0] ? inp.files[0].name : "";
  const upBtn = document.getElementById("uploadEvidenceBtn");
  if (inp.files[0]) upBtn.classList.remove("hidden");
  else upBtn.classList.add("hidden");
}

async function uploadEvidenceOnly() {
  const photoFile = document.getElementById("photoInput").files[0];
  if (!photoFile) return;
  const fd = new FormData();
  fd.append("photo", photoFile);
  fd.append("session_id", sessionId);
  fd.append("language", document.getElementById("langSelect").value);
  fd.append("fallback_transcript", "Uploaded photo evidence");
  fd.append("guided_flow", "true");
  fd.append("slow_tts", document.getElementById("slowTtsToggle").checked);
  const headers = {};
  if (citizenToken) headers["X-Citizen-Token"] = citizenToken;
  const res = await fetch("/api/voice/interact", { method: "POST", headers, body: fd });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    alert(err.detail || "Evidence upload failed");
    return;
  }
  const data = await res.json();
  renderInteractionResult(data);
  if (data.tracking_id && citizenToken) await refreshMyDashboard();
}

async function skipEvidence() {
  await sendTextInteraction("skip evidence", "typed");
}

async function toggleRecording() {
  if (!isRecording) {
    await startRecording();
  } else {
    stopRecording();
  }
}

async function startRecording() {
  const micBtn = document.getElementById("micBtn");
  const micLabel = document.getElementById("micLabel");
  const statusEl = document.getElementById("micStatus");
  audioChunks = [];
  browserTranscript = "";

  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    isRecording = true;
    micBtn.classList.add("mic-recording");
    micLabel.textContent = "Tap to Stop";
    statusEl.textContent = "Listening... speak naturally (Hindi, Tamil, Telugu, Hinglish, or English)";

    drawWaveform(stream);

    // Optional Browser SpeechRecognition parallel capture for Zero-Key mode
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRec) {
      recognition = new SpeechRec();
      const langMap = { hi: "hi-IN", ta: "ta-IN", te: "te-IN", kn: "kn-IN", en: "en-IN", auto: "hi-IN" };
      recognition.lang = langMap[document.getElementById("langSelect").value] || "hi-IN";
      recognition.continuous = true;
      recognition.interimResults = false;
      recognition.onresult = (e) => {
        for (let i = e.resultIndex; i < e.results.length; i++) {
          browserTranscript += " " + e.results[i][0].transcript;
        }
      };
      try { recognition.start(); } catch (_) {}
    }

    mediaRecorder = new MediaRecorder(stream);
    mediaRecorder.ondataavailable = (e) => {
      if (e.data.size > 0) audioChunks.push(e.data);
    };
    mediaRecorder.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      cancelAnimationFrame(animFrameId);
      if (recognition) { try { recognition.stop(); } catch (_) {} }
      const blob = new Blob(audioChunks, { type: "audio/webm" });
      await uploadVoiceBlob(blob);
    };
    mediaRecorder.start();
  } catch (err) {
    statusEl.textContent = "Mic permission denied or unavailable — use Wispr Flow Bar or Quick Presets above.";
  }
}

function stopRecording() {
  isRecording = false;
  document.getElementById("micBtn").classList.remove("mic-recording");
  document.getElementById("micLabel").textContent = "Tap to Speak";
  document.getElementById("micStatus").textContent = "Processing voice...";
  if (mediaRecorder && mediaRecorder.state !== "inactive") {
    mediaRecorder.stop();
  }
}

function drawWaveform(stream) {
  const canvas = document.getElementById("waveformCanvas");
  const ctx = canvas.getContext("2d");
  audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  const src = audioCtx.createMediaStreamSource(stream);
  const analyser = audioCtx.createAnalyser();
  analyser.fftSize = 128;
  src.connect(analyser);
  const data = new Uint8Array(analyser.frequencyBinCount);

  function frame() {
    analyser.getByteTimeDomainData(data);
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.lineWidth = 2;
    ctx.strokeStyle = "#ea580c";
    ctx.beginPath();
    const slice = canvas.width / data.length;
    let x = 0;
    for (let i = 0; i < data.length; i++) {
      const y = (data[i] / 128.0) * (canvas.height / 2);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
      x += slice;
    }
    ctx.stroke();
    animFrameId = requestAnimationFrame(frame);
  }
  frame();
}

async function uploadVoiceBlob(blob) {
  const fd = new FormData();
  fd.append("audio", blob, "voice.webm");
  fd.append("session_id", sessionId);
  fd.append("language", document.getElementById("langSelect").value);
  fd.append("fallback_transcript", browserTranscript.trim());
  fd.append("ephemeral_mode", document.getElementById("ephemeralToggle").checked);
  fd.append("slow_tts", document.getElementById("slowTtsToggle").checked);
  fd.append("guided_flow", "true");
  const photoFile = document.getElementById("photoInput").files[0];
  if (photoFile) fd.append("photo", photoFile);

  const headers = {};
  if (citizenToken) headers["X-Citizen-Token"] = citizenToken;
  const res = await fetch("/api/voice/interact", { method: "POST", headers, body: fd });
  const data = await res.json();
  if (data.raw_transcript || data.cleaned_transcript) {
    appendChatMessage("user", data.cleaned_transcript || data.raw_transcript, { source: data.stt_provider });
  }
  document.getElementById("micStatus").textContent = `Transcribed via ${data.stt_provider}`;
  renderInteractionResult(data);
  if (data.tracking_id && citizenToken) refreshMyDashboard();
}

function renderInteractionResult(data) {
  sessionId = data.session_id;

  lastReplyAudioBase64 = data.reply_audio_base64;
  lastReplyAudioMime = data.audio_mime_type;
  lastReplyText = data.reply_text;

  const replayBtn = document.getElementById("replayAudioBtn");
  if (replayBtn) replayBtn.classList.remove("hidden");

  // Render to Conversational Chat Stream
  appendChatMessage(
    "ai",
    data.reply_text,
    { llm: data.llm_provider, tts: data.tts_provider },
    data.reply_audio_base64,
    data.audio_mime_type,
    data.ticket
  );

  const missing = data.missing_slots || [];
  let stage = "problem";
  if (data.ticket) stage = "completed";
  else if (missing.includes("problem")) stage = "problem";
  else if (missing.includes("when_occurred")) stage = "when";
  else if (missing.includes("ward") || missing.includes("landmark")) stage = "location";
  updateSuggestions(data.detected_language || document.getElementById("langSelect").value, stage, missing);

  const replyBox = document.getElementById("replyBox");
  replyBox.classList.remove("hidden");

  const heardBox = document.getElementById("heardBox");
  if (data.raw_transcript) {
    heardBox.classList.remove("hidden");
    document.getElementById("heardText").textContent = data.raw_transcript;
  } else {
    heardBox.classList.add("hidden");
  }

  document.getElementById("replyText").textContent = data.reply_text;

  // Render Heard vs Cleaned self-correction chips
  const diffEl = document.getElementById("diffChips");
  if (data.self_corrections && data.self_corrections.length > 0) {
    diffEl.classList.remove("hidden");
    diffEl.innerHTML = `<span class="font-semibold text-slate-600">Self-Correction Resolved:</span> ` +
      data.self_corrections.map((c) => `<span class="diff-old">${escapeHtml(c.original)}</span> → <span class="diff-new">${escapeHtml(c.corrected)}</span>`).join(" ");
  } else {
    diffEl.classList.add("hidden");
  }

  document.getElementById("metaBadges").innerHTML = `
    <span class="px-2 py-0.5 rounded bg-white border">STT: ${escapeHtml(data.stt_provider)}</span>
    <span class="px-2 py-0.5 rounded bg-white border">Brain: ${escapeHtml(data.llm_provider)}</span>
    <span class="px-2 py-0.5 rounded bg-white border">TTS: ${escapeHtml(data.tts_provider)}</span>
  `;

  // Play audio or Browser speechSynthesis fallback
  const audioEl = document.getElementById("replyAudio");
  if (data.reply_audio_base64 && data.audio_mime_type) {
    audioEl.src = `data:${data.audio_mime_type};base64,${data.reply_audio_base64}`;
    audioEl.classList.remove("hidden");
    audioEl.play().catch(() => {});
  } else {
    audioEl.classList.add("hidden");
    if ("speechSynthesis" in window) {
      const utt = new SpeechSynthesisUtterance(data.reply_text);
      const bcpMap = { ta: "ta-IN", en: "en-IN", hi: "hi-IN", te: "te-IN", kn: "kn-IN" };
      const activeLang = (data.detected_language || document.getElementById("langSelect").value || "en").substring(0, 2);
      utt.lang = bcpMap[activeLang] || "en-IN";
      utt.rate = document.getElementById("slowTtsToggle").checked ? 0.85 : 1.0;
      window.speechSynthesis.speak(utt);
    }
  }

  // Update Live Ticket Card
  const t = data.ticket;
  const s = data.slots || {};
  currentTrackingId = data.tracking_id || (t ? t.tracking_id : null);
  document.getElementById("cardTrackingId").textContent = currentTrackingId || "Pending Slot-Fill";
  document.getElementById("cardDept").textContent = (t ? t.department : s.department) || "—";
  const distVal = (t ? t.district : s.district) || (currentCitizen ? currentCitizen.district : "—");
  const wardVal = (t ? t.ward : s.ward) || "—";
  document.getElementById("cardWard").textContent = `${distVal} · ${wardVal}`;
  document.getElementById("cardLandmark").textContent = (t ? t.landmark : s.landmark) || "—";
  document.getElementById("cardUrgency").textContent = `${(t ? t.urgency : s.urgency) || "MEDIUM"} (${data.sla_hours}h SLA)`;
  document.getElementById("cardWhen").textContent = s.when_occurred || "—";
  document.getElementById("cardEvidence").textContent = s.evidence_analysis || (t && t.evidence_photo_path ? "Proof verified & EXIF scrubbed" : "Pending proof upload");

  // Update 5-Step Guided Progress Bar
  const needProblem = missing.includes("problem");
  const needWhen = !needProblem && missing.includes("when_occurred");
  const needAddress = !needProblem && !needWhen && (missing.includes("ward") || missing.includes("landmark"));

  const activeCls = "p-2 rounded-xl bg-orange-500 text-white font-bold";
  const doneCls = "p-2 rounded-xl bg-emerald-600 text-white font-bold";
  const idleCls = "p-2 rounded-xl bg-slate-100 text-slate-600 font-semibold";
  if (currentTrackingId && t) {
    ["step1", "step2", "step3", "step4"].forEach((id) => (document.getElementById(id).className = doneCls));
    document.getElementById("step5").className = t.status === "RESOLVED" ? doneCls : activeCls;
  } else if (needProblem) {
    document.getElementById("step1").className = activeCls;
    ["step2", "step3", "step4", "step5"].forEach((id) => (document.getElementById(id).className = idleCls));
  } else if (needWhen) {
    document.getElementById("step1").className = doneCls;
    document.getElementById("step2").className = activeCls;
    ["step3", "step4", "step5"].forEach((id) => (document.getElementById(id).className = idleCls));
  } else if (needAddress) {
    document.getElementById("step1").className = doneCls;
    document.getElementById("step2").className = doneCls;
    document.getElementById("step3").className = activeCls;
    document.getElementById("step4").className = idleCls;
    document.getElementById("step5").className = idleCls;
  } else {
    document.getElementById("step1").className = doneCls;
    document.getElementById("step2").className = doneCls;
    document.getElementById("step3").className = doneCls;
    document.getElementById("step4").className = activeCls;
    document.getElementById("step5").className = idleCls;
  }

  const badge = document.getElementById("ticketStatusBadge");
  badge.textContent = t ? t.status : (data.missing_slots?.length ? `NEED: ${data.missing_slots.join(", ")}` : data.intent.toUpperCase());

  const actions = document.getElementById("ticketActions");
  const pdfBtn = document.getElementById("downloadPdfBtn");
  const verifyBox = document.getElementById("verifyLockBox");
  if (currentTrackingId) {
    actions.classList.remove("hidden");
    pdfBtn.href = `/api/tickets/${currentTrackingId}/pdf`;
    if (t && t.status === "PENDING_VERIFY") verifyBox.classList.remove("hidden");
    else verifyBox.classList.add("hidden");
  } else {
    actions.classList.add("hidden");
  }
}

async function citizenVerify(confirmed, trackingId = currentTrackingId) {
  const tid = trackingId || currentTrackingId;
  if (!tid) return;
  const headers = { "Content-Type": "application/json" };
  if (citizenToken) headers["X-Citizen-Token"] = citizenToken;

  const res = await fetch(`/api/tickets/${encodeURIComponent(tid)}/verify`, {
    method: "POST",
    headers,
    body: JSON.stringify({ confirmed, feedback_text: confirmed ? "Fixed" : "Still broken" }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    alert(err.detail || "Unable to update verification status");
    return;
  }
  const data = await res.json();
  if (tid === currentTrackingId) {
    document.getElementById("ticketStatusBadge").textContent = data.ticket.status;
    document.getElementById("verifyLockBox").classList.add("hidden");
  }
  if (citizenToken) {
    await refreshMyDashboard();
  }
}

async function simulateLifeEvent(eventType) {
  const res = await fetch("/api/schemes/life-event", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ household_id: 1, event_type: eventType }),
  });
  const data = await res.json();
  const names = (data.unlocked_schemes || []).map((s) => `• ${escapeHtml(s.name)}`).join("<br>");
  document.getElementById("schemeResult").innerHTML = `<div class="p-2 rounded bg-emerald-50 border border-emerald-200"><strong>${escapeHtml(data.alert_text)}</strong><br>${names}</div>`;
}

async function simulate2GCall() {
  const res = await fetch("/api/telephony/missed-call", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      phone_number: document.getElementById("sim2gPhone").value,
      spoken_query: document.getElementById("sim2gQuery").value,
      language: "hi",
    }),
  });
  const data = await res.json();
  document.getElementById("sim2gResult").innerHTML = `<div class="p-2 rounded bg-slate-100 border"><strong>${escapeHtml(data.channel)}</strong><br>${escapeHtml(data.sms_preview)}</div>`;
}

async function submitBribePing() {
  const res = await fetch("/api/vigilance/bribe-report", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      ward: document.getElementById("bribeWard").value,
      office_type: document.getElementById("bribeOffice").value,
      demanded_amount: Number(document.getElementById("bribeAmt").value || 0),
    }),
  });
  const data = await res.json();
  document.getElementById("bribeResult").textContent = data.message;
}
