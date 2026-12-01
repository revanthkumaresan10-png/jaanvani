/**
 * Full JanVaani Production Backend Handlers for Cloudflare Pages Functions + Cloudflare D1 (`env.DB`).
 */

import {
  PIPELINES,
  detectLanguage,
  extractSlotsDeterministic,
  getPipeline,
  resolveSelfCorrections,
} from "./pipelines.js";
import { generateGrievancePdf, generateNpciCorrectionPdf } from "./pdf.js";

function nowIso() {
  return new Date().toISOString();
}

function slaHoursForUrgency(urgency) {
  return { CRITICAL: 4, HIGH: 24, MEDIUM: 72, LOW: 168 }[urgency] || 72;
}

function computeClusterKey(ward, dept) {
  const norm = (s) => (s || "general").trim().toLowerCase().replace(/\s+/g, "_");
  return `${norm(ward)}::${norm(dept)}`;
}

async function hashPhone(val) {
  const data = new TextEncoder().encode(String(val || "").trim());
  const digest = await crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("")
    .slice(0, 16);
}

function randomToken(len = 24) {
  const bytes = new Uint8Array(len);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("").slice(0, 32);
}

export function jsonResp(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Headers": "Content-Type, X-Citizen-Token, X-Officer-Token",
      "Access-Control-Allow-Methods": "GET, POST, PATCH, DELETE, OPTIONS",
    },
  });
}

export function errResp(detail, status = 400) {
  return jsonResp({ detail }, status);
}

function safeJsonParse(str, fallback) {
  try {
    return str ? JSON.parse(str) : fallback;
  } catch {
    return fallback;
  }
}

function rowToCitizen(r) {
  if (!r) return null;
  return {
    id: r.id,
    user_id: r.user_id || null,
    phone: r.phone || null,
    google_email: r.google_email || null,
    full_name: r.full_name || null,
    district: r.district || "Coimbatore",
    kyc_verified: Boolean(r.kyc_verified),
    kyc_last4: r.kyc_last4 || null,
  };
}

function rowToOfficer(r) {
  if (!r) return null;
  return {
    id: r.id,
    officer_id: r.officer_id,
    full_name: r.full_name,
    district: r.district,
    department: r.department,
  };
}

function rowToTicket(r) {
  if (!r) return null;
  return {
    id: r.id,
    tracking_id: r.tracking_id,
    citizen_name: r.citizen_name || null,
    original_transcript: r.original_transcript,
    cleaned_transcript: r.cleaned_transcript,
    self_corrections: safeJsonParse(r.self_corrections_json, []),
    english_translation: r.english_translation,
    detected_language: r.detected_language || "en",
    department: r.department,
    category: r.category,
    district: r.district || "Coimbatore",
    ward: r.ward,
    landmark: r.landmark || null,
    urgency: r.urgency || "MEDIUM",
    status: r.status || "SUBMITTED",
    reopen_count: Number(r.reopen_count || 0),
    cluster_key: r.cluster_key,
    cluster_count: Number(r.cluster_count || 1),
    sla_deadline: r.sla_deadline,
    citizen_id: r.citizen_id !== undefined ? r.citizen_id : null,
    citizen_user_id: r.citizen_user_id || null,
    citizen_phone: r.citizen_phone || null,
    citizen_email: r.citizen_email || null,
    citizen_kyc_verified: r.citizen_kyc_verified !== undefined && r.citizen_kyc_verified !== null ? Boolean(r.citizen_kyc_verified) : null,
    citizen_district: r.citizen_district || null,
    assigned_officer: r.assigned_officer || null,
    officer_notes: r.officer_notes || null,
    evidence_photo_path: r.evidence_photo_path || null,
    audit_log: safeJsonParse(r.audit_log_json, []),
    created_at: r.created_at,
    updated_at: r.updated_at,
  };
}

function rowToScheme(r) {
  return {
    id: r.id,
    name: r.name,
    ministry: r.ministry,
    category: r.category,
    eligibility_rules: safeJsonParse(r.eligibility_rules_json, {}),
    benefit_summary: r.benefit_summary,
    required_documents: safeJsonParse(r.required_documents_json, []),
    state_scope: r.state_scope || "ALL",
    statutory_fee: Number(r.statutory_fee || 0),
    sla_days: Number(r.sla_days || 15),
  };
}

function computeCivicCredit(tickets, kycVerified) {
  const counts = { SUBMITTED: 0, IN_PROGRESS: 0, PENDING_VERIFY: 0, RESOLVED: 0 };
  for (const t of tickets) {
    if (counts[t.status] !== undefined) counts[t.status] += 1;
    else if (t.status === "REOPENED_DISPUTE" || t.status === "ESCALATED_NODAL") counts.IN_PROGRESS += 1;
  }
  const kycBonus = kycVerified ? 50 : 0;
  const totalPoints = tickets.length * 10 + counts.RESOLVED * 25 + kycBonus;
  const badgeTier = totalPoints >= 150 ? "Gold" : totalPoints >= 75 ? "Silver" : "Bronze";
  return {
    total_points: totalPoints,
    badge_tier: badgeTier,
    kyc_bonus: kycBonus,
    total_tickets: tickets.length,
    stage_counts: counts,
  };
}

async function generateTrackingId(db) {
  for (let i = 0; i < 20; i++) {
    const code = Math.floor(1000 + Math.random() * 9000);
    const candidate = `JV-2026-${code}`;
    const existing = await db.prepare("SELECT 1 FROM tickets WHERE tracking_id = ?").bind(candidate).first();
    if (!existing) return candidate;
  }
  return `JV-2026-${Date.now() % 100000}`;
}

async function refreshClusterCounts(db, clusterKey) {
  const row = await db.prepare("SELECT COUNT(*) AS cnt FROM tickets WHERE cluster_key = ?").bind(clusterKey).first();
  const count = Number(row?.cnt || 1);
  await db.prepare("UPDATE tickets SET cluster_count = ? WHERE cluster_key = ?").bind(count, clusterKey).run();
  return count;
}

async function synthesizeEdgeTts(text, langKey, slowTts, env) {
  const sarvamKey = env?.SARVAM_API_KEY;
  if (sarvamKey && text) {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 4500);
      const pipe = getPipeline(langKey);
      const resp = await fetch("https://api.sarvam.ai/text-to-speech", {
        method: "POST",
        signal: ctrl.signal,
        headers: { "api-subscription-key": sarvamKey, "Content-Type": "application/json" },
        body: JSON.stringify({
          inputs: [text.slice(0, 500)],
          target_language_code: pipe.sarvamLang || "ta-IN",
          model: "bulbul:v4-flash",
          pace: slowTts ? 0.85 : 1.0,
        }),
      });
      clearTimeout(timer);
      if (resp.ok) {
        const j = await resp.json();
        const b64 = j?.audios?.[0];
        if (b64) return { audio_base64: b64, mime_type: "audio/wav", provider: "sarvam:bulbul-v4-flash" };
      }
    } catch {
      // Fallback smoothly to browser speechSynthesis
    }
  }
  return { audio_base64: null, mime_type: null, provider: "browser_speech_synthesis" };
}

async function transcribeEdgeAudio(audioFile, languageHint, env) {
  if (!audioFile || audioFile.size === 0) {
    return { text: "", detected_language: languageHint !== "auto" ? languageHint : "ta", provider: "browser_fallback" };
  }
  const sarvamKey = env?.SARVAM_API_KEY;
  if (sarvamKey) {
    try {
      const fd = new FormData();
      fd.append("file", audioFile, audioFile.name || "audio.webm");
      fd.append("model", "saaras:v4");
      fd.append("mode", "codemix");
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 7000);
      const resp = await fetch("https://api.sarvam.ai/speech-to-text", {
        method: "POST",
        signal: ctrl.signal,
        headers: { "api-subscription-key": sarvamKey },
        body: fd,
      });
      clearTimeout(timer);
      if (resp.ok) {
        const d = await resp.json();
        if (d.transcript) {
          return {
            text: d.transcript.trim(),
            detected_language: (languageHint && languageHint !== "auto") ? languageHint.slice(0, 2) : (d.language_code || "ta").slice(0, 2),
            provider: "sarvam:saaras-v4",
          };
        }
      }
    } catch {
      // fall through
    }
  }
  const groqKey = env?.GROQ_API_KEY;
  if (groqKey) {
    try {
      const fd = new FormData();
      fd.append("file", audioFile, audioFile.name || "audio.webm");
      fd.append("model", "whisper-large-v3-turbo");
      if (languageHint && languageHint !== "auto") fd.append("language", languageHint.slice(0, 2));
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 7000);
      const resp = await fetch("https://api.groq.com/openai/v1/audio/transcriptions", {
        method: "POST",
        signal: ctrl.signal,
        headers: { Authorization: `Bearer ${groqKey}` },
        body: fd,
      });
      clearTimeout(timer);
      if (resp.ok) {
        const d = await resp.json();
        if (d.text) {
          return {
            text: d.text.trim(),
            detected_language: languageHint !== "auto" ? languageHint.slice(0, 2) : "ta",
            provider: "groq:whisper-large-v3-turbo",
          };
        }
      }
    } catch {
      // fall through
    }
  }
  return { text: "", detected_language: languageHint !== "auto" ? languageHint.slice(0, 2) : "ta", provider: "browser_fallback" };
}

async function processCivicTurnD1({
  db,
  env,
  rawText,
  sessionId,
  languageHint = "auto",
  sttProvider = "typed",
  hasPhoto = false,
  photoFilename = "evidence.jpg",
  ephemeralMode = false,
  slowTts = false,
  guidedFlow = true,
  citizenId = null,
  district = null,
  citizenName = null,
  citizenPhone = null,
}) {
  const sid = sessionId || `sess_${randomToken(8)}`;
  const existingRow = await db.prepare("SELECT * FROM sessions WHERE session_id = ?").bind(sid).first();
  let existingSlots = existingRow ? safeJsonParse(existingRow.current_slots_json, {}) : {};
  let history = existingRow ? safeJsonParse(existingRow.conversation_history_json, []) : [];
  if (district && !existingSlots.district) existingSlots.district = district;
  if (citizenName && !existingSlots.citizen_name) existingSlots.citizen_name = citizenName;
  if (citizenPhone && !existingSlots.phone) existingSlots.phone = citizenPhone;

  const { cleaned, corrections } = resolveSelfCorrections(rawText);
  const lang = detectLanguage(cleaned, languageHint);
  const pipe = getPipeline(lang);

  let { intent, slots, engTranslation } = extractSlotsDeterministic(cleaned, existingSlots);
  let llmProvider = `pipeline:${pipe.code}`;

  // Optional live Gemini extraction when configured
  const geminiKey = env?.GEMINI_API_KEY;
  if (geminiKey) {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 5000);
      const prompt =
        `You are JanVaani Civic AI. Extract structured JSON from citizen message.\n` +
        `Existing slots: ${JSON.stringify(existingSlots)}\nCitizen message: ${cleaned}\n` +
        `Return ONLY valid JSON with keys: intent (grievance|status_check|scheme_match|ekyc_medic|bribe_report), ` +
        `ward (e.g. 'Ward 14' or null), landmark (string or null), phone (10-digit mobile or null), when_occurred (string or null), ` +
        `department (MUST be one of 'Water Board','Electricity Board','Municipal Sanitation','Public Works (Roads)','Food & Civil Supplies','Municipal General'), ` +
        `category, urgency (CRITICAL|HIGH|MEDIUM|LOW), tracking_id (or null), english_translation.`;
      const gResp = await fetch(
        `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${encodeURIComponent(geminiKey)}`,
        {
          method: "POST",
          signal: ctrl.signal,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            contents: [{ parts: [{ text: prompt }] }],
            generationConfig: { responseMimeType: "application/json" },
          }),
        }
      );
      clearTimeout(timer);
      if (gResp.ok) {
        const gJson = await gResp.json();
        const rawJson = gJson?.candidates?.[0]?.content?.parts?.[0]?.text;
        if (rawJson) {
          const parsed = JSON.parse(rawJson);
          if (parsed.ward && !slots.ward) slots.ward = parsed.ward;
          if (parsed.landmark && !slots.landmark) slots.landmark = parsed.landmark;
          if (parsed.phone && !slots.phone) slots.phone = parsed.phone;
          if (parsed.when_occurred && !slots.when_occurred) slots.when_occurred = parsed.when_occurred;
          if (parsed.department && (!slots.department || slots.department === "Municipal General")) slots.department = parsed.department;
          if (parsed.category && !slots.category) slots.category = parsed.category;
          if (parsed.english_translation) engTranslation = parsed.english_translation;
          llmProvider = `gemini+pipeline:${pipe.code}`;
        }
      }
    } catch {
      // Deterministic pipeline stays primary fallback
    }
  }

  let effectiveEphemeral = ephemeralMode;
  if (intent === "bribe_report") effectiveEphemeral = true;

  let evidencePath = null;
  if (hasPhoto) {
    evidencePath = `/edge-evidence/${randomToken(6)}_${photoFilename}`;
    slots.evidence_checked = true;
    slots.evidence_analysis = `Evidence attached (${photoFilename}) & logged at ${nowIso().slice(0, 16)} UTC`;
    slots.incident_time = nowIso();
    if (slots.urgency === "MEDIUM") slots.urgency = "HIGH";
  } else if (["skip", "no photo", "no evidence", "illai", "nahi hai", "தவிர்", "छोड़ें", "स्किप", "వదిలేయండి", "ಬಿಡಿ"].some((k) => cleaned.toLowerCase().includes(k))) {
    slots.evidence_checked = true;
    slots.evidence_analysis = `Citizen skipped attachment | Logged at ${nowIso().slice(0, 16)} UTC`;
    slots.incident_time = slots.incident_time || nowIso();
  }

  let ticketOut = null;
  let trackingId = null;
  let matchedSchemes = [];
  let missingSlots = [];
  const slaHours = slaHoursForUrgency(slots.urgency);
  let replyText = "";

  if (intent === "status_check") {
    if (slots.tracking_id) {
      const trow = await db.prepare("SELECT * FROM tickets WHERE tracking_id = ?").bind(slots.tracking_id).first();
      if (trow) {
        ticketOut = rowToTicket(trow);
        trackingId = ticketOut.tracking_id;
        replyText = pipe.statusReply(trackingId, ticketOut.status, ticketOut.department, ticketOut.ward, ticketOut.assigned_officer);
      } else {
        replyText = pipe.notFound(slots.tracking_id);
      }
    } else {
      missingSlots = ["tracking_id"];
      replyText = pipe.askTrackingId;
    }
  } else if (intent === "scheme_match") {
    const sRes = await db.prepare("SELECT * FROM schemes LIMIT 6").all();
    matchedSchemes = (sRes.results || []).slice(0, 3).map(rowToScheme);
    replyText = pipe.schemeReply(matchedSchemes.map((s) => s.name));
  } else if (intent === "ekyc_medic") {
    replyText = pipe.ekycReply;
  } else if (intent === "bribe_report") {
    replyText = pipe.bribeReply;
  } else {
    if (guidedFlow && !slots.department) missingSlots.push("problem");
    if (guidedFlow && slots.department && !slots.when_occurred) missingSlots.push("when_occurred");
    if (!slots.ward) missingSlots.push("ward");
    if (!slots.landmark) missingSlots.push("landmark");
    if (guidedFlow && !slots.evidence_checked && !slots.phone) missingSlots.push("evidence");

    if (missingSlots.includes("problem")) {
      replyText = pipe.problemPrompt;
    } else if (missingSlots.includes("when_occurred")) {
      replyText = pipe.whenPrompt(slots.department, slots.category);
    } else if (missingSlots.includes("ward") || missingSlots.includes("landmark")) {
      const both = missingSlots.includes("ward") && missingSlots.includes("landmark");
      const onlyWard = missingSlots.includes("ward") && !missingSlots.includes("landmark");
      if (both) replyText = pipe.addressPhonePrompt(slots.ward, slots.department);
      else if (onlyWard) replyText = pipe.wardPhonePrompt;
      else replyText = pipe.landmarkPrompt(slots.ward, slots.department);
    } else if (missingSlots.includes("evidence")) {
      replyText = pipe.evidencePrompt(slots.department, slots.ward);
    } else {
      trackingId = await generateTrackingId(db);
      const effectiveDistrict = slots.district || district || "Coimbatore";
      slots.district = effectiveDistrict;
      const ckey = computeClusterKey(slots.ward, slots.department || "Municipal General");
      const now = nowIso();
      const deadline = new Date(Date.now() + slaHours * 3600 * 1000).toISOString();
      const audit = [
        { ts: now, actor: "citizen_voice", action: `Filed ${trackingId} & dispatched to ${effectiveDistrict} ${slots.department} Gov Desk` },
      ];
      const pHash = slots.phone ? await hashPhone(slots.phone) : null;
      await db
        .prepare(
          `INSERT INTO tickets (
            tracking_id, citizen_name, phone_hash, citizen_phone, original_transcript,
            cleaned_transcript, self_corrections_json, english_translation,
            detected_language, department, category, district, ward, landmark,
            urgency, status, reopen_count, cluster_key, cluster_count,
            sla_deadline, citizen_id, assigned_officer, officer_notes,
            evidence_photo_path, audit_log_json, created_at, updated_at
          ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'SUBMITTED', 0, ?, 1, ?, ?, ?, NULL, ?, ?, ?, ?)`
        )
        .bind(
          trackingId,
          citizenName || slots.citizen_name || null,
          pHash,
          slots.phone || null,
          rawText,
          cleaned,
          JSON.stringify(corrections),
          engTranslation,
          lang,
          slots.department || "Municipal General",
          slots.category || "Civic Grievance",
          effectiveDistrict,
          slots.ward,
          slots.landmark,
          slots.urgency || "MEDIUM",
          ckey,
          deadline,
          citizenId,
          `${effectiveDistrict} ${slots.department || "Ward"} Desk`,
          evidencePath,
          JSON.stringify(audit),
          now,
          now
        )
        .run();

      const clusterCnt = await refreshClusterCounts(db, ckey);
      const trow = await db.prepare("SELECT * FROM tickets WHERE tracking_id = ?").bind(trackingId).first();
      ticketOut = rowToTicket(trow);
      slots = {}; // reset session slots after creation
      replyText = pipe.confirmation(trackingId, ticketOut.department, slaHours, clusterCnt, ticketOut.ward, effectiveDistrict);
    }
  }

  history.push({ role: "user", text: cleaned, ts: nowIso() }, { role: "assistant", text: replyText, ts: nowIso() });
  const storedText = effectiveEphemeral ? JSON.stringify([]) : JSON.stringify(history.slice(-12));
  await db
    .prepare(
      `INSERT INTO sessions (session_id, intent, current_slots_json, missing_slots_json, conversation_history_json, language, ephemeral, updated_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?)
       ON CONFLICT(session_id) DO UPDATE SET
         intent = excluded.intent,
         current_slots_json = excluded.current_slots_json,
         missing_slots_json = excluded.missing_slots_json,
         conversation_history_json = excluded.conversation_history_json,
         language = excluded.language,
         ephemeral = excluded.ephemeral,
         updated_at = excluded.updated_at`
    )
    .bind(
      sid,
      intent,
      JSON.stringify(effectiveEphemeral ? {} : slots),
      JSON.stringify(missingSlots),
      storedText,
      lang,
      effectiveEphemeral ? 1 : 0,
      nowIso()
    )
    .run();

  const tts = await synthesizeEdgeTts(replyText, lang, slowTts, env);
  return {
    session_id: sid,
    raw_transcript: effectiveEphemeral ? "[EPHEMERAL_REDACTED]" : rawText,
    cleaned_transcript: effectiveEphemeral ? "[EPHEMERAL_REDACTED]" : cleaned,
    self_corrections: corrections,
    detected_language: lang,
    intent,
    slots,
    missing_slots: missingSlots,
    reply_text: replyText,
    reply_audio_base64: tts.audio_base64,
    audio_mime_type: tts.mime_type,
    tracking_id: trackingId,
    ticket: ticketOut,
    matched_schemes: matchedSchemes,
    statutory_fee_text: "Official Fee: Rs 0 (Free Public Service)",
    sla_hours: slaHours,
    ephemeral_mode: effectiveEphemeral,
    stt_provider: sttProvider,
    llm_provider: llmProvider,
    tts_provider: tts.provider,
  };
}

const TICKET_SELECT_JOIN = `
  SELECT t.*,
         c.user_id AS citizen_user_id,
         COALESCE(t.citizen_phone, c.phone) AS citizen_phone,
         c.google_email AS citizen_email,
         c.full_name AS citizen_account_name,
         c.kyc_verified AS citizen_kyc_verified,
         c.district AS citizen_district
  FROM tickets t
  LEFT JOIN citizens c ON t.citizen_id = c.id
`;

export async function handleApiRequest(request, env) {
  if (request.method === "OPTIONS") {
    return jsonResp({ ok: true }, 200);
  }
  const db = env.DB;
  if (!db) {
    return errResp("Cloudflare D1 binding `DB` is not attached.", 500);
  }

  const url = new URL(request.url);
  const path = url.pathname;
  const method = request.method.toUpperCase();

  // ---------------- HEALTH ----------------
  if (path === "/api/health" && method === "GET") {
    return jsonResp({
      status: "ok",
      app: "JanVaani",
      version: "0.2.0-cloudflare-d1",
      zero_key_mode: !(env.GEMINI_API_KEY || env.SARVAM_API_KEY || env.GROQ_API_KEY),
      providers: {
        gemini: env.GEMINI_API_KEY ? "configured (Cloudflare Edge)" : "deterministic 5-lang brain",
        sarvam: env.SARVAM_API_KEY ? "configured (saaras:v4 / bulbul:v4-flash)" : "browser_fallback",
        groq: env.GROQ_API_KEY ? "configured (whisper-large-v3-turbo)" : "browser_fallback",
        cloudflare_d1: "configured (Cloudflare D1 Production Edge)",
        cloudflare_pages: "active (Zero Tunnel Native Workers)",
        browser_fallback: "always ready (Web Speech + 5-Language Pipelines)",
      },
    });
  }

  // ---------------- CITIZEN AUTH ----------------
  if (path === "/api/auth/citizen/register" && method === "POST") {
    const body = await request.json();
    const uid = String(body.user_id || "").trim().toLowerCase();
    const phone = String(body.phone || "").trim();
    const password = String(body.password || "demo123");
    const fullName = String(body.full_name || "Citizen User").trim();
    const district = body.district || "Coimbatore";
    const token = randomToken();
    const pwHash = await hashPhone(password);

    const crow = await db.prepare("SELECT * FROM citizens WHERE user_id = ? OR phone = ?").bind(uid, phone).first();
    if (crow) {
      await db
        .prepare("UPDATE citizens SET session_token = ?, district = COALESCE(?, district), full_name = COALESCE(?, full_name), user_id = ?, password_hash = ? WHERE id = ?")
        .bind(token, district, fullName, uid, pwHash, crow.id)
        .run();
      const updated = await db.prepare("SELECT * FROM citizens WHERE id = ?").bind(crow.id).first();
      return jsonResp({ session_token: token, citizen: rowToCitizen(updated) });
    }
    const pHash = await hashPhone(phone);
    const ins = await db
      .prepare("INSERT INTO citizens (user_id, password_hash, phone, phone_hash, full_name, district, kyc_verified, session_token, created_at) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)")
      .bind(uid, pwHash, phone, pHash, fullName, district, token, nowIso())
      .run();
    const created = await db.prepare("SELECT * FROM citizens WHERE id = ?").bind(ins.meta.last_row_id).first();
    return jsonResp({ session_token: token, citizen: rowToCitizen(created) });
  }

  if (path === "/api/auth/citizen/login" && method === "POST") {
    const body = await request.json();
    const rawUid = String(body.user_id || "").trim();
    const uid = rawUid.toLowerCase();
    const password = String(body.password || "");
    const token = randomToken();
    const pwHash = await hashPhone(password);

    let crow = await db
      .prepare("SELECT * FROM citizens WHERE user_id = ? OR phone = ? OR phone LIKE ?")
      .bind(uid, rawUid, `%${rawUid.replace(/[+\s]/g, "")}`)
      .first();

    if (!crow) {
      const ins = await db
        .prepare("INSERT INTO citizens (user_id, password_hash, full_name, district, kyc_verified, session_token, created_at) VALUES (?, ?, ?, 'Coimbatore', 0, ?, ?)")
        .bind(uid, pwHash, rawUid || "Citizen", token, nowIso())
        .run();
      crow = await db.prepare("SELECT * FROM citizens WHERE id = ?").bind(ins.meta.last_row_id).first();
    } else {
      await db.prepare("UPDATE citizens SET session_token = ?, password_hash = COALESCE(password_hash, ?) WHERE id = ?").bind(token, pwHash, crow.id).run();
      crow = await db.prepare("SELECT * FROM citizens WHERE id = ?").bind(crow.id).first();
    }
    return jsonResp({ session_token: token, citizen: rowToCitizen(crow) });
  }

  if (path === "/api/auth/citizen/send-otp" && method === "POST") {
    const body = await request.json();
    const phone = String(body.phone || "").trim();
    const code = "123456";
    const exp = new Date(Date.now() + 10 * 60000).toISOString();
    await db
      .prepare("INSERT INTO otp_codes (phone, code, expires_at) VALUES (?, ?, ?) ON CONFLICT(phone) DO UPDATE SET code = excluded.code, expires_at = excluded.expires_at")
      .bind(phone, code, exp)
      .run();
    return jsonResp({ status: "otp_sent", phone, demo_otp: code, message: `Demo OTP sent to ${phone}: ${code}` });
  }

  if (path === "/api/auth/citizen/verify-otp" && method === "POST") {
    const body = await request.json();
    const phone = String(body.phone || "").trim();
    const code = String(body.code || "").trim();
    const district = body.district || "Coimbatore";
    const otpRow = await db.prepare("SELECT code FROM otp_codes WHERE phone = ?").bind(phone).first();
    if (!otpRow || otpRow.code !== code) return errResp("Invalid or expired OTP code", 400);

    const token = randomToken();
    const pHash = await hashPhone(phone);
    let crow = await db.prepare("SELECT * FROM citizens WHERE phone = ?").bind(phone).first();
    if (!crow) {
      const ins = await db
        .prepare("INSERT INTO citizens (phone, phone_hash, district, kyc_verified, session_token, created_at) VALUES (?, ?, ?, 0, ?, ?)")
        .bind(phone, pHash, district, token, nowIso())
        .run();
      crow = await db.prepare("SELECT * FROM citizens WHERE id = ?").bind(ins.meta.last_row_id).first();
    } else {
      await db.prepare("UPDATE citizens SET session_token = ?, district = ? WHERE id = ?").bind(token, district, crow.id).run();
      crow = await db.prepare("SELECT * FROM citizens WHERE id = ?").bind(crow.id).first();
    }
    return jsonResp({ session_token: token, citizen: rowToCitizen(crow) });
  }

  if (path === "/api/auth/citizen/google" && method === "POST") {
    const body = await request.json();
    const email = String(body.email || "").trim().toLowerCase();
    const fullName = body.full_name || email.split("@")[0];
    const district = body.district || "Coimbatore";
    const token = randomToken();
    let crow = await db.prepare("SELECT * FROM citizens WHERE google_email = ?").bind(email).first();
    if (!crow) {
      const ins = await db
        .prepare("INSERT INTO citizens (google_email, full_name, district, kyc_verified, session_token, created_at) VALUES (?, ?, ?, 0, ?, ?)")
        .bind(email, fullName, district, token, nowIso())
        .run();
      crow = await db.prepare("SELECT * FROM citizens WHERE id = ?").bind(ins.meta.last_row_id).first();
    } else {
      await db.prepare("UPDATE citizens SET session_token = ?, full_name = COALESCE(full_name, ?), district = ? WHERE id = ?").bind(token, fullName, district, crow.id).run();
      crow = await db.prepare("SELECT * FROM citizens WHERE id = ?").bind(crow.id).first();
    }
    return jsonResp({ session_token: token, citizen: rowToCitizen(crow) });
  }

  if (path === "/api/auth/citizen/kyc" && method === "POST") {
    const token = request.headers.get("X-Citizen-Token");
    if (!token) return errResp("Citizen token required", 401);
    const crow = await db.prepare("SELECT * FROM citizens WHERE session_token = ?").bind(token).first();
    if (!crow) return errResp("Invalid citizen session", 401);
    const body = await request.json();
    const last4 = String(body.aadhaar_last4 || "").trim().slice(-4);
    if (!/^\d{4}$/.test(last4)) return errResp("Provide valid 4-digit Aadhaar suffix", 400);
    await db
      .prepare("UPDATE citizens SET full_name = ?, kyc_verified = 1, kyc_last4 = ? WHERE id = ?")
      .bind(String(body.full_name || "").trim() || crow.full_name, last4, crow.id)
      .run();
    const updated = await db.prepare("SELECT * FROM citizens WHERE id = ?").bind(crow.id).first();
    return jsonResp({ citizen: rowToCitizen(updated), kyc_status: "verified" });
  }

  if (path === "/api/auth/citizen/me" && method === "GET") {
    const token = request.headers.get("X-Citizen-Token");
    if (!token) return errResp("Citizen token required", 401);
    const crow = await db.prepare("SELECT * FROM citizens WHERE session_token = ?").bind(token).first();
    if (!crow) return errResp("Invalid citizen session", 401);
    const citizen = rowToCitizen(crow);

    let q = "SELECT * FROM tickets WHERE citizen_id = ?";
    const bindParams = [citizen.id];
    if (citizen.phone) {
      const pHash = await hashPhone(citizen.phone);
      q = "SELECT * FROM tickets WHERE citizen_id = ? OR citizen_phone = ? OR phone_hash = ?";
      bindParams.push(citizen.phone, pHash);
    }
    q += " ORDER BY id DESC";
    const tRes = await db.prepare(q).bind(...bindParams).all();
    const tickets = (tRes.results || []).map(rowToTicket);
    const credit = computeCivicCredit(tickets, citizen.kyc_verified);
    return jsonResp({ citizen, my_tickets: tickets, civic_credit: credit });
  }

  // ---------------- OFFICER AUTH ----------------
  if (path === "/api/auth/officer/login" && method === "POST") {
    const body = await request.json();
    const rawId = String(body.officer_id || "").trim();
    const rawPw = String(body.password || "").trim();

    let orow = await db.prepare("SELECT * FROM officers WHERE officer_id = ? OR LOWER(district) = LOWER(?)").bind(rawId, rawId).first();
    const pwHash = await hashPhone(rawPw);
    const universal = ["demo123", "admin123", "officer123", "tn-admin-2026", "admin"].includes(rawPw);
    if (!universal && (!orow || orow.password_hash !== pwHash)) {
      return errResp("Invalid officer ID or password", 401);
    }

    if (!orow) {
      const distName = rawId.replace(/_off$|-off$|_admin$/i, "").replace(/\b\w/g, (c) => c.toUpperCase());
      let offId = rawId.toLowerCase().replace(/\s+/g, "_");
      if (!offId.endsWith("_off") && offId !== "admin") offId = `${offId}_off`;
      const demoHash = await hashPhone("demo123");
      const ins = await db
        .prepare("INSERT INTO officers (officer_id, password_hash, full_name, district, department, created_at) VALUES (?, ?, ?, ?, ?, ?)")
        .bind(offId, demoHash, `District Officer (${distName})`, distName, "District Collectorate & Municipal Desk", nowIso())
        .run();
      orow = await db.prepare("SELECT * FROM officers WHERE id = ?").bind(ins.meta.last_row_id).first();
    }

    const token = randomToken();
    await db.prepare("UPDATE officers SET session_token = ? WHERE id = ?").bind(token, orow.id).run();
    return jsonResp({ officer_token: token, officer: rowToOfficer(orow) });
  }

  if (path === "/api/auth/officer/me" && method === "GET") {
    const token = request.headers.get("X-Officer-Token");
    if (!token) return errResp("Officer token required", 401);
    const orow = await db.prepare("SELECT * FROM officers WHERE session_token = ?").bind(token).first();
    if (!orow) return errResp("Invalid officer token", 401);
    return jsonResp({ officer: rowToOfficer(orow) });
  }

  // ---------------- VOICE & TEXT INTERACTION ----------------
  if (path === "/api/voice/greet" && method === "GET") {
    const langParam = (url.searchParams.get("language") || "ta").slice(0, 2).toLowerCase();
    const slowTts = url.searchParams.get("slow_tts") === "true";
    const pipe = getPipeline(langParam);
    const tts = await synthesizeEdgeTts(pipe.greeting, pipe.code, slowTts, env);
    return jsonResp({
      language: pipe.code,
      greeting_text: pipe.greeting,
      audio_base64: tts.audio_base64,
      audio_mime_type: tts.mime_type,
      tts_provider: tts.provider,
    });
  }

  if (path === "/api/text/interact" && method === "POST") {
    const body = await request.json();
    const citToken = request.headers.get("X-Citizen-Token");
    const crow = citToken ? await db.prepare("SELECT id, district, full_name, phone FROM citizens WHERE session_token = ?").bind(citToken).first() : null;
    const result = await processCivicTurnD1({
      db,
      env,
      rawText: body.text || "",
      sessionId: body.session_id,
      languageHint: body.language || "auto",
      sttProvider: body.source || "typed",
      ephemeralMode: Boolean(body.ephemeral_mode),
      slowTts: Boolean(body.slow_tts),
      guidedFlow: body.guided_flow !== false,
      citizenId: crow?.id || null,
      district: crow?.district || null,
      citizenName: crow?.full_name || null,
      citizenPhone: crow?.phone || null,
    });
    return jsonResp(result);
  }

  if (path === "/api/voice/interact" && method === "POST") {
    const fd = await request.formData();
    const audioFile = fd.get("audio");
    const photoFile = fd.get("photo");
    const language = String(fd.get("language") || "auto");
    const fallback = String(fd.get("fallback_transcript") || "").trim();
    const sessionId = fd.get("session_id") ? String(fd.get("session_id")) : null;
    const ephemeralMode = String(fd.get("ephemeral_mode") || "false") === "true";
    const slowTts = String(fd.get("slow_tts") || "false") === "true";
    const guidedFlow = String(fd.get("guided_flow") || "false") === "true";
    const districtForm = fd.get("district") ? String(fd.get("district")) : null;

    const sttRes = await transcribeEdgeAudio(audioFile instanceof File ? audioFile : null, language, env);
    const transcript = sttRes.text || fallback;
    if (!transcript) {
      const langKey = language !== "auto" ? language.slice(0, 2).toLowerCase() : "ta";
      const pipe = getPipeline(langKey);
      const tts = await synthesizeEdgeTts(pipe.noAudio, pipe.code, slowTts, env);
      return jsonResp({
        session_id: sessionId || "no_speech",
        raw_transcript: "",
        cleaned_transcript: "",
        self_corrections: [],
        detected_language: pipe.code,
        intent: "general_help",
        slots: {},
        missing_slots: ["speech"],
        reply_text: pipe.noAudio,
        reply_audio_base64: tts.audio_base64,
        audio_mime_type: tts.mime_type,
        stt_provider: sttRes.provider,
        llm_provider: "none",
        tts_provider: tts.provider,
      });
    }

    const citToken = request.headers.get("X-Citizen-Token");
    const crow = citToken ? await db.prepare("SELECT id, district, full_name, phone FROM citizens WHERE session_token = ?").bind(citToken).first() : null;
    const lockedLang = (language && language !== "auto") ? language.slice(0, 2).toLowerCase() : sttRes.detected_language;

    const result = await processCivicTurnD1({
      db,
      env,
      rawText: transcript,
      sessionId,
      languageHint: lockedLang,
      sttProvider: sttRes.provider,
      hasPhoto: Boolean(photoFile && photoFile instanceof File && photoFile.size > 0),
      photoFilename: photoFile instanceof File ? photoFile.name : "evidence.jpg",
      ephemeralMode,
      slowTts,
      guidedFlow,
      citizenId: crow?.id || null,
      district: districtForm || crow?.district || null,
      citizenName: crow?.full_name || null,
      citizenPhone: crow?.phone || null,
    });
    return jsonResp(result);
  }

  // ---------------- TICKETS ----------------
  if (path === "/api/tickets/npci-correction/pdf" && method === "GET") {
    const bytes = generateNpciCorrectionPdf(
      url.searchParams.get("citizen_name") || "Citizen",
      url.searchParams.get("ward") || "Ward 14",
      url.searchParams.get("issue") || "Aadhaar-ABPS-NPCI Bank Seeding Mismatch"
    );
    return new Response(bytes, {
      status: 200,
      headers: {
        "Content-Type": "application/pdf",
        "Content-Disposition": 'attachment; filename="JanVaani_NPCI_Correction.pdf"',
      },
    });
  }

  let mPdf = path.match(/^\/api\/tickets\/([^/]+)\/pdf$/);
  if (mPdf && method === "GET") {
    const tid = decodeURIComponent(mPdf[1]).toUpperCase();
    const row = await db.prepare("SELECT * FROM tickets WHERE tracking_id = ?").bind(tid).first();
    if (!row) return errResp(`Ticket ${tid} not found`, 404);
    const ticket = rowToTicket(row);
    const bytes = generateGrievancePdf(ticket);
    return new Response(bytes, {
      status: 200,
      headers: {
        "Content-Type": "application/pdf",
        "Content-Disposition": `attachment; filename="${ticket.tracking_id}.pdf"`,
      },
    });
  }

  let mVerify = path.match(/^\/api\/tickets\/([^/]+)\/verify$/);
  if (mVerify && method === "POST") {
    const tid = decodeURIComponent(mVerify[1]).toUpperCase();
    const row = await db.prepare("SELECT * FROM tickets WHERE tracking_id = ?").bind(tid).first();
    if (!row) return errResp(`Ticket ${tid} not found`, 404);
    const body = await request.json();

    const citToken = request.headers.get("X-Citizen-Token");
    if (citToken) {
      const crow = await db.prepare("SELECT id FROM citizens WHERE session_token = ?").bind(citToken).first();
      if (!crow) return errResp("Invalid citizen session", 401);
      if (row.citizen_id !== null && crow.id !== row.citizen_id) return errResp("Ticket belongs to another citizen", 403);
    }

    const audit = safeJsonParse(row.audit_log_json, []);
    let reopenCount = Number(row.reopen_count || 0);
    let assignedOfficer = row.assigned_officer;
    let newStatus;
    if (body.confirmed) {
      newStatus = "RESOLVED";
      audit.push({ ts: nowIso(), actor: "citizen_voice_verify", action: "Citizen confirmed resolution -> Ticket RESOLVED" });
    } else {
      reopenCount += 1;
      if (reopenCount > 2) {
        newStatus = "ESCALATED_NODAL";
        assignedOfficer = "Senior District Nodal Officer";
        audit.push({ ts: nowIso(), actor: "citizen_voice_verify", action: `Dispute #${reopenCount} exceeded cap -> ESCALATED_NODAL` });
      } else {
        newStatus = "REOPENED_DISPUTE";
        audit.push({ ts: nowIso(), actor: "citizen_voice_verify", action: `Citizen disputed closure (reopen #${reopenCount}): ${body.feedback_text || "Issue unresolved"}` });
      }
    }

    await db
      .prepare("UPDATE tickets SET status = ?, reopen_count = ?, assigned_officer = ?, audit_log_json = ?, updated_at = ? WHERE tracking_id = ?")
      .bind(newStatus, reopenCount, assignedOfficer, JSON.stringify(audit), nowIso(), tid)
      .run();

    const updated = rowToTicket(await db.prepare("SELECT * FROM tickets WHERE tracking_id = ?").bind(tid).first());
    let civicCredit = null;
    if (updated.citizen_id !== null) {
      const tRes = await db.prepare("SELECT * FROM tickets WHERE citizen_id = ? ORDER BY id DESC").bind(updated.citizen_id).all();
      const kycRow = await db.prepare("SELECT kyc_verified FROM citizens WHERE id = ?").bind(updated.citizen_id).first();
      civicCredit = computeCivicCredit((tRes.results || []).map(rowToTicket), Boolean(kycRow?.kyc_verified));
    }
    return jsonResp({ ticket: updated, civic_credit: civicCredit });
  }

  let mVouch = path.match(/^\/api\/tickets\/([^/]+)\/ward-vouch$/);
  if (mVouch && method === "POST") {
    const tid = decodeURIComponent(mVouch[1]).toUpperCase();
    const row = await db.prepare("SELECT * FROM tickets WHERE tracking_id = ?").bind(tid).first();
    if (!row) return errResp(`Ticket ${tid} not found`, 404);
    const body = await request.json();
    if (String(body.ward || "").trim().toLowerCase() !== String(row.ward || "").trim().toLowerCase()) {
      return errResp("Ward mismatch: neighbor vouch must come from the same ward", 400);
    }
    const pHash = await hashPhone(body.household_phone || "");
    const audit = safeJsonParse(row.audit_log_json, []);
    if (audit.some((e) => e.vouch_hash === pHash)) return errResp("This household has already vouched for this ticket", 409);

    audit.push({
      ts: nowIso(),
      actor: "ward_neighbor_audit",
      vouch_hash: pHash,
      still_broken: Boolean(body.still_broken),
      action: `Ward neighbor vouch recorded (${body.still_broken ? "still broken" : "fixed"})`,
    });
    const brokenVouches = audit.filter((e) => e.vouch_hash && e.still_broken).length;
    let newStatus = row.status;
    let reopenCount = Number(row.reopen_count || 0);
    if (brokenVouches >= 3 && (row.status === "PENDING_VERIFY" || row.status === "RESOLVED")) {
      reopenCount += 1;
      newStatus = reopenCount > 2 ? "ESCALATED_NODAL" : "REOPENED_DISPUTE";
    }
    await db
      .prepare("UPDATE tickets SET status = ?, reopen_count = ?, audit_log_json = ?, updated_at = ? WHERE tracking_id = ?")
      .bind(newStatus, reopenCount, JSON.stringify(audit), nowIso(), tid)
      .run();
    const updated = rowToTicket(await db.prepare("SELECT * FROM tickets WHERE tracking_id = ?").bind(tid).first());
    return jsonResp({ ticket: updated, broken_vouches: brokenVouches });
  }

  let mTicketGet = path.match(/^\/api\/tickets\/([^/]+)$/);
  if (mTicketGet && method === "GET") {
    const tid = decodeURIComponent(mTicketGet[1]).toUpperCase();
    const row = await db.prepare("SELECT * FROM tickets WHERE tracking_id = ?").bind(tid).first();
    if (!row) return errResp(`Ticket ${tid} not found`, 404);
    return jsonResp(rowToTicket(row));
  }

  // ---------------- OFFICER PORTAL ----------------
  if (path === "/api/officer/tickets" && method === "GET") {
    const offToken = request.headers.get("X-Officer-Token");
    let scopedDistrict = url.searchParams.get("district") || null;
    if (offToken) {
      const orow = await db.prepare("SELECT district FROM officers WHERE session_token = ?").bind(offToken).first();
      if (!orow) return errResp("Invalid officer session", 401);
      scopedDistrict = orow.district === "ALL" ? scopedDistrict : orow.district;
    }

    const dept = url.searchParams.get("department");
    const urgency = url.searchParams.get("urgency");
    const statusParam = url.searchParams.get("status");
    const ward = url.searchParams.get("ward");
    const citizenOnly = url.searchParams.get("citizen_only") === "true";
    const search = url.searchParams.get("search");

    let q = `${TICKET_SELECT_JOIN} WHERE 1=1`;
    const params = [];
    if (scopedDistrict) {
      q += " AND LOWER(t.district) = LOWER(?)";
      params.push(scopedDistrict);
    }
    if (dept) {
      q += " AND t.department = ?";
      params.push(dept);
    }
    if (urgency) {
      q += " AND t.urgency = ?";
      params.push(urgency);
    }
    if (statusParam && statusParam.trim().toUpperCase() !== "ALL") {
      const stNorm = statusParam.trim().toUpperCase();
      if (stNorm === "NEW") q += " AND t.status = 'SUBMITTED'";
      else if (stNorm === "REOPENED") q += " AND t.status IN ('REOPENED_DISPUTE', 'ESCALATED_NODAL')";
      else {
        q += " AND t.status = ?";
        params.push(stNorm);
      }
    }
    if (ward) {
      q += " AND t.ward = ?";
      params.push(ward);
    }
    if (citizenOnly) q += " AND t.citizen_id IS NOT NULL";
    if (search && search.trim()) {
      const like = `%${search.trim().toLowerCase()}%`;
      q +=
        " AND (LOWER(t.tracking_id) LIKE ? OR LOWER(COALESCE(t.citizen_name, c.full_name, '')) LIKE ? OR LOWER(COALESCE(c.user_id, '')) LIKE ? OR LOWER(COALESCE(c.phone, '')) LIKE ? OR LOWER(t.ward) LIKE ? OR LOWER(t.department) LIKE ? OR LOWER(t.english_translation) LIKE ?)";
      params.push(like, like, like, like, like, like, like);
    }
    q += `
      ORDER BY
        CASE WHEN t.status = 'RESOLVED' THEN 1 ELSE 0 END ASC,
        CASE t.status WHEN 'REOPENED_DISPUTE' THEN 1 WHEN 'ESCALATED_NODAL' THEN 1 WHEN 'SUBMITTED' THEN 2 WHEN 'IN_PROGRESS' THEN 3 WHEN 'PENDING_VERIFY' THEN 4 ELSE 5 END ASC,
        CASE t.urgency WHEN 'CRITICAL' THEN 1 WHEN 'HIGH' THEN 2 WHEN 'MEDIUM' THEN 3 ELSE 4 END ASC,
        t.id DESC
    `;
    const tRes = await db.prepare(q).bind(...params).all();
    const tickets = (tRes.results || []).map(rowToTicket);

    let cq = "SELECT cluster_key, ward, department, COUNT(*) AS report_count FROM tickets WHERE status != 'RESOLVED'";
    const cParams = [];
    if (scopedDistrict) {
      cq += " AND LOWER(district) = LOWER(?)";
      cParams.push(scopedDistrict);
    }
    cq += " GROUP BY cluster_key HAVING COUNT(*) >= 2 ORDER BY report_count DESC";
    const cRes = await db.prepare(cq).bind(...cParams).all();
    const clusters = cRes.results || [];

    let kq = "SELECT status, urgency FROM tickets";
    const kParams = [];
    if (scopedDistrict) {
      kq += " WHERE LOWER(district) = LOWER(?)";
      kParams.push(scopedDistrict);
    }
    const allRows = (await db.prepare(kq).bind(...kParams).all()).results || [];
    const kpis = {
      total: allRows.length,
      submitted: allRows.filter((r) => r.status === "SUBMITTED").length,
      in_progress: allRows.filter((r) => r.status === "IN_PROGRESS").length,
      critical: allRows.filter((r) => r.urgency === "CRITICAL" && r.status !== "RESOLVED").length,
      pending_verify: allRows.filter((r) => r.status === "PENDING_VERIFY").length,
      reopened: allRows.filter((r) => r.status === "REOPENED_DISPUTE").length,
      escalated: allRows.filter((r) => r.status === "ESCALATED_NODAL").length,
      resolved: allRows.filter((r) => r.status === "RESOLVED").length,
    };
    return jsonResp({ tickets, clusters, kpis });
  }

  let mOffPatch = path.match(/^\/api\/officer\/tickets\/([^/]+)$/);
  if (mOffPatch && method === "PATCH") {
    const tid = decodeURIComponent(mOffPatch[1]).toUpperCase();
    const offToken = request.headers.get("X-Officer-Token");
    let orow = null;
    if (offToken) {
      orow = await db.prepare("SELECT officer_id, full_name, district FROM officers WHERE session_token = ?").bind(offToken).first();
      if (!orow) return errResp("Invalid officer session", 401);
    }
    const row = await db.prepare("SELECT * FROM tickets WHERE tracking_id = ?").bind(tid).first();
    if (!row) return errResp(`Ticket ${tid} not found`, 404);
    if (orow && orow.district !== "ALL" && (row.district || "").trim().toLowerCase() !== orow.district.trim().toLowerCase()) {
      return errResp("Ticket belongs to another district", 403);
    }

    const payload = await request.json();
    const reqStatus = payload.status;
    const lockApplied = reqStatus === "RESOLVED";
    const enforcedStatus = lockApplied ? "PENDING_VERIFY" : reqStatus;

    let effectiveOfficer = payload.assigned_officer || null;
    if (!effectiveOfficer && orow) {
      const ex = (row.assigned_officer || "").trim();
      if (!ex || ex.endsWith("Desk") || ex.startsWith("District Officer")) effectiveOfficer = orow.full_name;
    }

    const actor = payload.assigned_officer || orow?.full_name || row.assigned_officer || "officer";
    const audit = safeJsonParse(row.audit_log_json, []);
    audit.push({
      ts: nowIso(),
      actor,
      action: lockApplied
        ? "Officer marked work done -> locked to PENDING_VERIFY awaiting citizen voice check"
        : `Status updated to ${enforcedStatus}`,
    });

    await db
      .prepare(
        `UPDATE tickets SET status = ?, assigned_officer = COALESCE(?, assigned_officer), officer_notes = COALESCE(?, officer_notes), audit_log_json = ?, updated_at = ? WHERE tracking_id = ?`
      )
      .bind(enforcedStatus, effectiveOfficer, payload.officer_notes || null, JSON.stringify(audit), nowIso(), tid)
      .run();

    const updated = rowToTicket(await db.prepare(`${TICKET_SELECT_JOIN} WHERE t.tracking_id = ?`).bind(tid).first());
    return jsonResp({ ticket: updated, anti_paper_closure_lock_applied: lockApplied });
  }

  if (path === "/api/officer/tokens" && method === "POST") {
    const offToken = request.headers.get("X-Officer-Token");
    if (!offToken) return errResp("Officer authentication required", 401);
    const orow = await db.prepare("SELECT officer_id, full_name, district, department FROM officers WHERE session_token = ?").bind(offToken).first();
    if (!orow) return errResp("Invalid officer session", 401);

    const payload = await request.json();
    const district = orow.district !== "ALL" ? orow.district : (payload.district || "Coimbatore");
    let citizenId = null;
    let pHash = null;
    const cleanPhone = (payload.citizen_phone || "").trim();
    if (cleanPhone) {
      pHash = await hashPhone(cleanPhone);
      const crow = await db.prepare("SELECT id FROM citizens WHERE phone = ? OR phone_hash = ?").bind(cleanPhone, pHash).first();
      if (crow) citizenId = crow.id;
    }

    const tid = await generateTrackingId(db);
    const cat = payload.category || "general";
    const ckey = computeClusterKey(payload.ward, payload.department);
    const slaH = slaHoursForUrgency(payload.urgency || "MEDIUM");
    const slaDeadline = new Date(Date.now() + slaH * 3600000).toISOString();
    const now = nowIso();
    const note = payload.officer_notes || `Registered via Admin/Officer Grievance Token Desk by ${orow.full_name}`;
    const audit = [{ ts: now, actor: `${orow.full_name} (${orow.officer_id})`, action: `Token ${tid} generated and stored by ${orow.department} Admin Desk`, source: "officer_desk", notes: note }];

    await db
      .prepare(
        `INSERT INTO tickets (
          tracking_id, citizen_name, phone_hash, citizen_phone, original_transcript, cleaned_transcript,
          self_corrections_json, english_translation, detected_language, department,
          category, district, ward, landmark, urgency, status, reopen_count,
          cluster_key, cluster_count, sla_deadline, citizen_id, assigned_officer,
          officer_notes, audit_log_json, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, '[]', ?, 'en', ?, ?, ?, ?, ?, ?, 'SUBMITTED', 0, ?, 1, ?, ?, ?, ?, ?, ?, ?)`
      )
      .bind(
        tid,
        payload.citizen_name || "Walk-in Citizen",
        pHash,
        cleanPhone || null,
        payload.description,
        payload.description,
        payload.description,
        payload.department,
        cat,
        district,
        payload.ward,
        payload.landmark || null,
        payload.urgency || "MEDIUM",
        ckey,
        slaDeadline,
        citizenId,
        orow.full_name,
        note,
        JSON.stringify(audit),
        now,
        now
      )
      .run();
    await refreshClusterCounts(db, ckey);
    const ticket = rowToTicket(await db.prepare(`${TICKET_SELECT_JOIN} WHERE t.tracking_id = ?`).bind(tid).first());
    return jsonResp({ ok: true, token_id: tid, ticket, message: `Token ${tid} generated and stored successfully.` });
  }

  if (path === "/api/officer/tokens/history" && method === "GET") {
    const offToken = request.headers.get("X-Officer-Token");
    if (!offToken) return errResp("Officer authentication required", 401);
    const orow = await db.prepare("SELECT officer_id, full_name, district, department FROM officers WHERE session_token = ?").bind(offToken).first();
    if (!orow) return errResp("Invalid officer session", 401);

    const sourceType = url.searchParams.get("source_type");
    const statusParam = url.searchParams.get("status");
    const districtParam = url.searchParams.get("district");
    const search = url.searchParams.get("search");
    const scopedDistrict = orow.district === "ALL" ? districtParam : orow.district;

    let q = `${TICKET_SELECT_JOIN} WHERE 1=1`;
    const params = [];
    if (scopedDistrict) {
      q += " AND LOWER(t.district) = LOWER(?)";
      params.push(scopedDistrict);
    }
    if (statusParam && statusParam.trim().toUpperCase() !== "ALL") {
      const stNorm = statusParam.trim().toUpperCase();
      if (stNorm === "NEW") q += " AND t.status = 'SUBMITTED'";
      else if (stNorm === "REOPENED") q += " AND t.status IN ('REOPENED_DISPUTE', 'ESCALATED_NODAL')";
      else {
        q += " AND t.status = ?";
        params.push(stNorm);
      }
    }
    if (search && search.trim()) {
      const like = `%${search.trim().toLowerCase()}%`;
      q +=
        " AND (LOWER(t.tracking_id) LIKE ? OR LOWER(COALESCE(t.citizen_name, c.full_name, '')) LIKE ? OR LOWER(COALESCE(c.user_id, '')) LIKE ? OR LOWER(COALESCE(c.phone, '')) LIKE ? OR LOWER(t.ward) LIKE ? OR LOWER(t.department) LIKE ? OR LOWER(t.english_translation) LIKE ?)";
      params.push(like, like, like, like, like, like, like);
    }
    q += " ORDER BY t.id DESC";

    const rows = (await db.prepare(q).bind(...params).all()).results || [];
    const tokens = [];
    let offCount = 0;
    let citCount = 0;
    let resCount = 0;

    for (const r of rows) {
      const audit = safeJsonParse(r.audit_log_json, []);
      const isOff =
        audit.some((e) => e.source === "officer_desk" || (e.action || "").includes("Admin/Officer") || (e.action || "").includes("Admin Desk")) ||
        Boolean(r.officer_notes && r.officer_notes.includes("Admin/Officer"));
      if (isOff) offCount++;
      else citCount++;
      if (r.status === "RESOLVED") resCount++;
      if (sourceType === "officer_desk" && !isOff) continue;
      if (sourceType === "citizen" && isOff) continue;
      tokens.push({
        tracking_id: r.tracking_id,
        source: isOff ? "officer_desk" : "citizen_portal",
        source_label: isOff ? "Admin / Officer Desk" : "Citizen Voice Portal",
        citizen_name: r.citizen_name || r.citizen_account_name || "Citizen",
        citizen_user_id: r.citizen_user_id || null,
        citizen_phone: r.citizen_phone || null,
        citizen_kyc_verified: r.citizen_kyc_verified ? Boolean(r.citizen_kyc_verified) : false,
        district: r.district,
        ward: r.ward,
        department: r.department,
        category: r.category,
        urgency: r.urgency,
        status: r.status,
        english_translation: r.english_translation,
        original_transcript: r.original_transcript,
        landmark: r.landmark,
        assigned_officer: r.assigned_officer,
        officer_notes: r.officer_notes,
        reopen_count: r.reopen_count,
        audit_log: audit,
        created_at: r.created_at,
        updated_at: r.updated_at,
      });
    }
    return jsonResp({
      tokens,
      stats: { total: rows.length, officer_desk: offCount, citizen_submitted: citCount, resolved: resCount },
    });
  }

  let mTokenSingle = path.match(/^\/api\/officer\/tokens\/([^/]+)\/history$/);
  if (mTokenSingle && method === "GET") {
    const offToken = request.headers.get("X-Officer-Token");
    if (!offToken) return errResp("Officer authentication required", 401);
    const orow = await db.prepare("SELECT district FROM officers WHERE session_token = ?").bind(offToken).first();
    if (!orow) return errResp("Invalid officer session token", 401);

    const tid = decodeURIComponent(mTokenSingle[1]).toUpperCase();
    const row = await db.prepare(`${TICKET_SELECT_JOIN} WHERE t.tracking_id = ?`).bind(tid).first();
    if (!row) return errResp(`Token ${tid} not found`, 404);
    if (orow.district !== "ALL" && (row.district || "").trim().toLowerCase() !== orow.district.trim().toLowerCase()) {
      return errResp("Token belongs to another district", 403);
    }
    const ticket = rowToTicket(row);
    return jsonResp({ token_id: ticket.tracking_id, ticket, audit_log: ticket.audit_log, created_at: ticket.created_at, updated_at: ticket.updated_at });
  }

  if (path === "/api/officer/briefings" && method === "GET") {
    const rows = (await db.prepare("SELECT * FROM officer_briefings ORDER BY id DESC LIMIT 20").all()).results || [];
    return jsonResp({
      briefings: rows.map((r) => ({
        id: r.id,
        source: r.source,
        officer_id: r.officer_id,
        ward: r.ward,
        title: r.title,
        summary: r.summary,
        linked_ticket_ids: safeJsonParse(r.linked_ticket_ids_json, []),
        created_at: r.created_at,
      })),
    });
  }

  if (path === "/api/officer/wispr-sync" && method === "POST") {
    const body = await request.json();
    const linked = (await db.prepare("SELECT tracking_id FROM tickets WHERE ward = ? ORDER BY id DESC LIMIT 5").bind(body.ward || "Ward 14").all()).results || [];
    const linkedIds = linked.map((r) => r.tracking_id);
    const now = nowIso();
    await db
      .prepare("INSERT INTO officer_briefings (source, officer_id, ward, title, summary, linked_ticket_ids_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)")
      .bind(body.source || "wispr_mcp_notetaker", body.officer_id || "officer_01", body.ward || "Ward 14", body.title || "Field Inspection", body.summary || "", JSON.stringify(linkedIds), now)
      .run();
    return jsonResp({ synced: true, ward: body.ward, linked_ticket_ids: linkedIds, created_at: now });
  }

  // ---------------- SCHEMES ----------------
  if (path === "/api/schemes" && method === "GET") {
    const rows = (await db.prepare("SELECT * FROM schemes ORDER BY id ASC").all()).results || [];
    return jsonResp(rows.map(rowToScheme));
  }

  if (path === "/api/schemes/match" && method === "POST") {
    const req = await request.json();
    const all = ((await db.prepare("SELECT * FROM schemes ORDER BY id ASC").all()).results || []).map(rowToScheme);
    let matched = all.filter((s) => {
      const rules = s.eligibility_rules || {};
      if (s.state_scope !== "ALL" && req.state && !["ALL", s.state_scope.toUpperCase()].includes(req.state.toUpperCase())) return false;
      if (rules.min_age && req.age !== undefined && req.age !== null && Number(req.age) < Number(rules.min_age)) return false;
      return true;
    });
    if (!matched.length) matched = all.slice(0, 2);
    const names = matched.slice(0, 3).map((s) => s.name).join(", ");
    return jsonResp({
      matched_schemes: matched,
      spoken_summary: `You qualify for ${matched.length} schemes including ${names}. Statutory application fee is Rs 0.`,
      statutory_fee_text: "Official Fee: Rs 0 (Free Public Service)",
    });
  }

  if (path === "/api/schemes/life-event" && method === "POST") {
    const req = await request.json();
    const hid = req.household_id || 1;
    const hrow = await db.prepare("SELECT * FROM households WHERE id = ?").bind(hid).first();
    const all = ((await db.prepare("SELECT * FROM schemes ORDER BY id ASC").all()).results || []).map(rowToScheme);
    const profile = hrow ? safeJsonParse(hrow.profile_json, {}) : { age: 60 };
    if (req.event_type === "turned_60") profile.age = Math.max(Number(profile.age || 60), 60);
    if (hrow) {
      const triggers = safeJsonParse(hrow.life_event_triggers_json, []);
      triggers.push(req.event_type);
      await db.prepare("UPDATE households SET profile_json = ?, life_event_triggers_json = ? WHERE id = ?").bind(JSON.stringify(profile), JSON.stringify(triggers), hid).run();
    }
    const unlocked = all.filter((s) => (req.event_type === "turned_60" ? s.name.includes("Pension") || s.eligibility_rules?.min_age === 60 : true));
    const names = (unlocked.length ? unlocked : all.slice(0, 2)).slice(0, 2).map((s) => s.name).join(", ");
    return jsonResp({
      household_id: hid,
      event_type: req.event_type,
      unlocked_schemes: unlocked.length ? unlocked : all.slice(0, 2),
      alert_text: `Once-Only Benefit Alert: You unlocked ${names}! Official Fee Rs 0.`,
    });
  }

  // ---------------- TELEPHONY (2G MISSED CALL) ----------------
  if (path === "/api/telephony/missed-call" && method === "POST") {
    const body = await request.json();
    const interaction = await processCivicTurnD1({
      db,
      env,
      rawText: body.spoken_query || "",
      languageHint: body.language || "hi",
      sttProvider: "2g_missed_call_ivr",
      guidedFlow: false,
    });
    const digits = String(body.phone_number || "").replace(/\D/g, "");
    const masked = digits.length >= 4 ? `******${digits.slice(-4)}` : "******";
    const tid = interaction.tracking_id || "PENDING-SLOT";
    return jsonResp({
      callback_initiated: true,
      channel: "2G_PSTN_MISSED_CALL_CALLBACK",
      phone_masked: masked,
      sms_preview: `JanVaani SMS to ${masked}: Ticket ${tid} | Fee: Rs 0 | Reply: ${interaction.reply_text.slice(0, 110)}`,
      interaction,
    });
  }

  // ---------------- VIGILANCE ----------------
  if (path === "/api/vigilance/bribe-report" && method === "POST") {
    const body = await request.json();
    const ins = await db
      .prepare("INSERT INTO vigilance_reports (ward, office_type, officer_role, demanded_amount, service_type, created_at) VALUES (?, ?, ?, ?, ?, ?)")
      .bind(body.ward || "Ward 14", body.office_type || "Municipal", body.officer_role || "Clerk / Agent", Number(body.demanded_amount || 0), body.service_type || "Civic Service", nowIso())
      .run();
    return jsonResp({
      status: "logged_anonymously",
      ephemeral: true,
      report_id: ins.meta.last_row_id,
      message: `Anonymous alert logged for ${body.ward} (${body.office_type}). Zero PII stored.`,
    });
  }

  if (path === "/api/vigilance/summary" && method === "GET") {
    const hotspots =
      (
        await db
          .prepare("SELECT ward, COUNT(*) AS report_count, ROUND(AVG(demanded_amount)) AS avg_demanded_amount FROM vigilance_reports GROUP BY ward ORDER BY report_count DESC")
          .all()
      ).results || [];
    const recent =
      (
        await db
          .prepare("SELECT id, ward, office_type, officer_role, demanded_amount, service_type, created_at FROM vigilance_reports ORDER BY id DESC LIMIT 10")
          .all()
      ).results || [];
    return jsonResp({ hotspots, recent_reports: recent });
  }

  return errResp(`API endpoint not found: ${method} ${path}`, 404);
}
