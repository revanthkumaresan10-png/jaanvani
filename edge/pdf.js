/**
 * Minimal pure-JS PDF 1.4 generator for Cloudflare Pages Edge Workers.
 * Produces crisp, valid downloadable PDF files with zero native dependencies.
 */

function escapePdfText(s) {
  return String(s || "")
    .replace(/[^\x20-\x7E]/g, " ")
    .replace(/\\/g, "\\\\")
    .replace(/\(/g, "\\(")
    .replace(/\)/g, "\\)");
}

function buildSimplePdf(lines) {
  const safeLines = lines.slice(0, 38);
  let streamContent = "BT\n/F1 16 Tf\n50 760 Td\n";
  safeLines.forEach((line, idx) => {
    const escaped = escapePdfText(line);
    if (idx === 0) {
      streamContent += `(${escaped}) Tj\n/F1 10 Tf\n0 -24 Td\n`;
    } else {
      streamContent += `(${escaped}) Tj\n0 -16 Td\n`;
    }
  });
  streamContent += "ET\n";

  const objs = [
    "1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
    "2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
    "3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
    `4 0 obj\n<< /Length ${streamContent.length} >>\nstream\n${streamContent}endstream\nendobj\n`,
    "5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
  ];

  let pdf = "%PDF-1.4\n";
  const offsets = [0];
  for (const obj of objs) {
    offsets.push(pdf.length);
    pdf += obj;
  }
  const xrefPos = pdf.length;
  pdf += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n`;
  for (let i = 1; i <= objs.length; i++) {
    pdf += `${String(offsets[i]).padStart(10, "0")} 00000 n \n`;
  }
  pdf += `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xrefPos}\n%%EOF\n`;
  return new TextEncoder().encode(pdf);
}

export function generateGrievancePdf(ticket) {
  const lines = [
    `JanVaani Official Grievance Petition - ${ticket.tracking_id}`,
    `----------------------------------------------------------------`,
    `Tracking ID       : ${ticket.tracking_id}`,
    `Status            : ${ticket.status}`,
    `District & Ward   : ${ticket.district || "Coimbatore"} / ${ticket.ward || "Ward"}`,
    `Department        : ${ticket.department}`,
    `Category          : ${ticket.category}`,
    `Urgency & SLA     : ${ticket.urgency} (Deadline: ${(ticket.sla_deadline || "").slice(0, 19)})`,
    `Citizen Name      : ${ticket.citizen_name || "Citizen"}`,
    `Landmark          : ${ticket.landmark || "N/A"}`,
    `Assigned Officer  : ${ticket.assigned_officer || "District Desk"}`,
    `Statutory Fee     : Rs 0 (Free Public Service - CPGRAMS / RTI Eligible)`,
    `----------------------------------------------------------------`,
    `English Summary   :`,
    ...(String(ticket.english_translation || ticket.cleaned_transcript || "").match(/.{1,78}/g) || ["Civic grievance"]),
    `----------------------------------------------------------------`,
    `Audit History:`,
    ...((ticket.audit_log || []).slice(-6).map((a) => `- ${(a.ts || "").slice(0, 16)} [${a.actor}]: ${a.action}`)),
  ];
  return buildSimplePdf(lines);
}

export function generateNpciCorrectionPdf(citizenName, ward, issue) {
  const lines = [
    "JanVaani e-KYC Medic - NPCI / Aadhaar Bank Mapper Correction Form",
    "----------------------------------------------------------------",
    `Applicant Name    : ${citizenName || "Citizen"}`,
    `Ward / Location   : ${ward || "Ward 14"}`,
    `Diagnostic Issue  : ${issue || "Aadhaar-ABPS-NPCI Bank Seeding Mismatch"}`,
    `Statutory Fee     : Rs 0 (100% Free CSC / Panchayat Service)`,
    "----------------------------------------------------------------",
    "Instructions for CSC / Bank Branch Officer:",
    "1. Verify citizen Aadhaar demographic details and perform iris/face auth.",
    "2. Link / re-seed Aadhaar number to active DBT bank account in NPCI mapper.",
    "3. Stamp & return acknowledgment to citizen without charging any fee.",
    `Generated UTC     : ${new Date().toISOString()}`,
  ];
  return buildSimplePdf(lines);
}
