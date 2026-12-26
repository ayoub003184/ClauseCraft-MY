"use strict";
const $ = id => document.getElementById(id);
const escapeHtml = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const human = value => String(value).replaceAll("_", " ").toLowerCase().replace(/^./, c => c.toUpperCase());
let profiles = [], inputMode = "file", currentAnalysis = null, currentContract = null;
let reviewRevision = 0, generationRevision = 0;
const categories = {red:"Discuss", amber:"Discuss", green:"Positive point", grey:"Not found", informational:"Located term"};

async function request(path, options = {}) {
  let response;
  try { response = await fetch(path, options); }
  catch { throw new Error("Cannot reach the local server. Check that ClauseCraft is running."); }
  const data = await response.json();
  if (!response.ok) {
    let detail = data.detail;
    if (Array.isArray(detail)) detail = detail.map(d => `${d.loc?.slice(1).join(" ") || "Input"}: ${d.msg}`).join("; ");
    if (data.validation) detail = [...(data.validation.schema_errors || []), ...(data.validation.contradictions || []).map(c => c.message), ...(data.validation.follow_up_questions || []).map(q => q.question)].map(v => typeof v === "string" ? v : JSON.stringify(v)).join(" ");
    throw new Error(detail || "The request could not be completed.");
  }
  return data;
}
const post = (path, payload) => request(path, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
function status(id, message, error = false) { $(id).textContent = message; $(id).classList.toggle("error", error); }
async function busy(id, statusId, label, action) {
  const button = $(id), original = button.innerHTML;
  if (button.disabled) return;
  button.disabled = true; button.textContent = label; button.classList.add("busy");
  try { await action(); } catch (error) { status(statusId, error.message, true); }
  finally { button.disabled = false; button.innerHTML = original; button.classList.remove("busy"); }
}
function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob), anchor = document.createElement("a");
  anchor.href = url; anchor.download = filename; anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function switchWorkspace(name) {
  document.querySelectorAll("[data-workspace]").forEach(button => {
    const active = button.dataset.workspace === name;
    button.classList.toggle("active", active); button.setAttribute("aria-pressed", active);
  });
  $("reviewWorkspace").hidden = name !== "review"; $("generateWorkspace").hidden = name !== "generate";
  $("pageTitle").textContent = name === "review" ? "Review agreement" : "Generate agreement";
  $("pageHint").textContent = "";
}
function invalidateReview() {
  reviewRevision++; currentAnalysis = null; $("reviewResults").hidden = true;
  status("reviewStatus", "");
}
function setInputMode(mode) {
  inputMode = mode; invalidateReview();
  $("fileInputPanel").hidden = mode !== "file"; $("textInputPanel").hidden = mode !== "text";
  document.querySelectorAll("[data-input-mode]").forEach(button => {
    const active = button.dataset.inputMode === mode;
    button.classList.toggle("active", active); button.setAttribute("aria-pressed", active);
  });
}
function updateRoles() {
  const roles = profiles.find(p => p.id === $("documentType").value)?.perspectives || ["neutral"];
  $("roleLabel").hidden = roles.length === 1;
  $("perspective").innerHTML = roles.map(role => `<option value="${escapeHtml(role)}">${role === "neutral" ? "Neutral review" : escapeHtml(human(role))}</option>`).join("");
}
function switchResultTab(name) {
  ["findings","summary","fields","source"].forEach(key => { $(`${key}Panel`).hidden = key !== name; });
  document.querySelectorAll("[data-result-tab]").forEach(button => {
    const active = button.dataset.resultTab === name;
    button.classList.toggle("active", active); button.setAttribute("aria-pressed", active);
  });
}
function findingHTML(f, clickable = true) {
  const ev = f.evidence;
  const evidence = ev ? `<${clickable ? "button" : "div"} class="evidence" ${clickable ? `data-start="${Number(ev.start_char)}" data-end="${Number(ev.end_char)}"` : ""}>${ev.page_number ? `Page ${Number(ev.page_number)} · ` : ""}${escapeHtml(ev.source_text)}</${clickable ? "button" : "div"}>` : "";
  return `<article class="finding"><div class="finding-top"><span class="tag ${escapeHtml(f.category)}">${escapeHtml(categories[f.category] || f.category)}</span><strong>${escapeHtml(human(f.topic))}</strong>${f.perspective !== "neutral" ? `<span class="muted small">${escapeHtml(human(f.perspective))}</span>` : ""}</div><p>${escapeHtml(f.finding)}</p><p class="guidance">${escapeHtml(f.discussion_guidance)}</p>${evidence}</article>`;
}
function renderFindings() {
  if (!currentAnalysis) return;
  const filter = $("findingFilter").value;
  const findings = currentAnalysis.findings.slice().sort((a,b) => ["red","amber","green","grey","informational"].indexOf(a.category) - ["red","amber","green","grey","informational"].indexOf(b.category)).filter(f => filter === "all" || (filter === "discussion" ? ["red","amber"].includes(f.category) : f.category === filter));
  $("findingsList").innerHTML = findings.map(f => findingHTML(f)).join("") || '<div class="empty">No findings in this category.</div>';
}
function showEvidence(start, end) {
  // Python uses Unicode code points. JS string slicing uses UTF-16 code units.
  const text = Array.from(currentAnalysis?.document.clean_text || "");
  if (!Number.isInteger(start) || !Number.isInteger(end) || start < 0 || end > text.length || end <= start) return;
  switchResultTab("source");
  const mark = document.createElement("mark");
  mark.id = "sourceHighlight";
  mark.textContent = text.slice(start,end).join("");
  $("sourceText").replaceChildren(text.slice(0,start).join(""), mark, text.slice(end).join(""));
  $("sourceHighlight").scrollIntoView({behavior:"smooth", block:"center"});
}
function renderSummary(data) {
  if (data.summary.summary_text !== undefined) {
    $("summaryPanel").innerHTML = data.summary.summary_text.split("\n").filter(Boolean).map((line, index) => {
      const ev = data.summary.evidence?.[index];
      return `<div class="summary-item">${escapeHtml(line)}${ev ? `<button class="text-button" data-start="${Number(ev.start_char)}" data-end="${Number(ev.end_char)}">View source ↗</button>` : ""}</div>`;
    }).join("") || '<p class="empty">No summary available.</p>';
    return;
  }
  const items = [];
  function collect(obj, name) {
    if (!obj || typeof obj !== "object") return;
    if ("status" in obj) { if (obj.status === "present") items.push(`<div class="summary-item"><h3>${escapeHtml(human(name))}</h3>${escapeHtml(obj.value || obj.summary)}</div>`); return; }
    Object.entries(obj).forEach(([key,value]) => collect(value,key));
  }
  collect(data.summary.sections, ""); $("summaryPanel").innerHTML = items.join("") || '<p class="empty">No terms found.</p>';
}
function renderReview(data) {
  currentAnalysis = data;
  $("reviewResults").hidden = false;
  $("resultTitle").textContent = data.type_detection.label;
  $("resultMeta").textContent = `${data.processing.page_count} page${data.processing.page_count === 1 ? "" : "s"} · ${data.processing.ocr_used ? "OCR used" : "Text extracted"} · ${human(data.perspective)}`;
  const notices = [];
  if (data.type_detection.needs_confirmation) notices.push("Confirm the document type using the selector above.");
  if (data.review_method === "experimental_rules_v1") notices.push("Experimental review · Check findings against the full agreement.");
  if (data.processing.warnings.length) notices.push(...data.processing.warnings);
  $("reviewNotice").hidden = !notices.length; $("reviewNotice").textContent = notices.join(" ");
  const count = category => data.findings.filter(f => category.includes(f.category)).length;
  $("findingCounts").innerHTML = [["Discuss", count(["red","amber"]),"discussion"],["Positive points",count(["green"]),"green"],["Not found",count(["grey"]),"grey"],["Located terms",count(["informational"]),"informational"]].map(([title,n,filter]) => `<button class="metric" data-filter="${filter}" aria-label="${escapeHtml(title)}: ${n}"><strong>${n}</strong><span>${title}</span></button>`).join("");
  $("findingFilter").value = "all"; renderFindings(); renderSummary(data);
  $("sourceText").textContent = data.document.clean_text;
  $("fieldsPanel").innerHTML = `<div class="table-scroll"><table><thead><tr><th>Term</th><th>Status</th><th>Wording / value</th></tr></thead><tbody>${Object.entries(data.extraction.fields).map(([name,field]) => `<tr><td>${escapeHtml(human(name))}</td><td>${escapeHtml(field.status === "ambiguous" ? "Multiple matches" : human(field.status))}</td><td class="term-value">${Array.isArray(field.value) ? `<details><summary>${field.value.length} passages</summary><ul>${field.value.map(v => `<li>${escapeHtml(v)}</li>`).join("")}</ul></details>` : escapeHtml(field.value)}${field.evidence ? `<button class="text-button" data-start="${Number(field.evidence.start_char)}" data-end="${Number(field.evidence.end_char)}">Source ↗</button>` : ""}</td></tr>`).join("")}</tbody></table></div>`;
  $("reviewDetails").innerHTML = `<p>${escapeHtml(data.analysis_id)} · ${escapeHtml(human(data.review_method))}</p><ul>${(data.summary.limitations || []).map(item => `<li>${escapeHtml(item)}</li>`).join("")}<li>Confidence values are rule scores, not calibrated probabilities.</li><li>OCR currently reads English. Review numbers, dates and unclear scans.</li></ul>`;
  switchResultTab("findings");
  $("reviewResults").scrollIntoView({behavior:"smooth",block:"start"});
}
async function analyse() {
  await busy("analyseButton", "reviewStatus", "Reviewing…", async () => {
    const revision = reviewRevision;
    currentAnalysis = null; $("reviewResults").hidden = true;
    status("reviewStatus", inputMode === "file" ? "Reading document. Scanned pages may take a moment…" : "Reviewing terms…");
    let data;
    if (inputMode === "file") {
      const file = $("reviewFile").files[0];
      if (!file) throw new Error("Choose a file first.");
      if (!/\.(pdf|docx|txt)$/i.test(file.name)) throw new Error("Use a PDF, DOCX or TXT file.");
      if (file.size > 20 * 1024 * 1024) throw new Error("File exceeds 20 MB.");
      const body = new FormData(); body.append("file", file); body.append("perspective", $("perspective").value); body.append("document_type", $("documentType").value);
      data = await request("/api/v1/analyses/upload", {method:"POST", body});
    } else {
      if ($("reviewText").value.trim().length < 20) throw new Error("Paste at least 20 characters of agreement text.");
      data = await post("/api/v1/analyses", {text:$("reviewText").value, perspective:$("perspective").value, document_type:$("documentType").value});
    }
    if (revision !== reviewRevision) { status("reviewStatus", "Input changed. Review again to update the results."); return; }
    status("reviewStatus", "Review complete"); renderReview(data);
  });
}

const examples = {
  residential_tenancy: 'RESIDENTIAL TENANCY AGREEMENT\n\nBetween LANDLORD_1 (the "Landlord") and TENANT_1 (the "Tenant") for Unit 3, Example Residence, Kuala Lumpur.\n\n1. RENT\n1.1 Monthly rent is RM2,000.00 payable on the 1st day of each month.\n\n2. DEPOSIT\n2.1 The security deposit is RM4,000.00.\n2.2 The Landlord shall refund the deposit within 30 days after handover.\n\n3. ENTRY\n3.1 The Landlord may enter without prior notice.\n\n4. REPAIRS\n4.1 The Landlord is responsible for structural repairs.\n\n5. LAW\n5.1 This agreement is governed by the laws of Malaysia.',
  commercial_tenancy: 'COMMERCIAL LEASE AGREEMENT\n\nThe Landlord lets office space to the Tenant for business use.\nMonthly rent is RM5,000 payable on the first day of each month.\nThe Tenant pays service charges of RM400 per month.\nThe Tenant is responsible for fit-out and reinstatement of the premises.\nThe security deposit is RM10,000.\nEither party may terminate with 60 days written notice.\nAmendments must be in writing and signed by both parties.\nThe lease is governed by the laws of Malaysia.',
  employment: 'EMPLOYMENT CONTRACT\n\nBetween Example Employer and Example Employee.\nThe employee is appointed as a software developer from 1 January 2027.\nMonthly salary is RM5,000, payable on the last day of the month.\nWorking hours are 9am to 5pm, Monday to Friday.\nAnnual leave is 16 days per year.\nThe probation period is three months.\nEither party may terminate with 30 days written notice.\nAmendments must be in writing and signed by both parties.\nThis agreement is governed by the laws of Malaysia.',
  service: 'SERVICES AGREEMENT\n\nBetween Example Client and Example Service Provider.\nThe scope of services includes the development of a website.\nFees of RM8,000 are payable against milestone invoices.\nThe completion date is 30 June 2027.\nAcceptance requires successful completion of the agreed test cases.\nIntellectual property in paid deliverables transfers to the client.\nThe provider has unlimited liability for all losses.\nAmendments must be in writing and signed by both parties.\nEither party may terminate with 30 days written notice.',
  supplier: 'SUPPLY AGREEMENT\n\nBetween Example Buyer and Example Supplier.\nThe goods consist of 100 office chairs matching the attached specifications.\nThe price is RM30,000, payable within 30 days of invoice.\nDelivery is due on 1 March 2027.\nThe buyer may inspect and reject damaged goods within seven days.\nThe warranty covers manufacturing defects for twelve months.\nTitle and risk of loss pass upon delivery and acceptance.\nReplacement goods must be provided within fourteen days.\nAmendments must be in writing and signed by both parties.',
  nda: 'NON-DISCLOSURE AGREEMENT\n\nBetween the Disclosing Party and the Receiving Party.\nConfidential information includes product designs disclosed for evaluating a proposed collaboration.\nConfidential information excludes information in the public domain or independently developed by the receiving party.\nThe receiving party shall use confidential information only for the permitted purpose.\nDisclosure is limited to representatives with a need to know.\nThe confidentiality obligation survives for three years.\nThe receiving party must return or destroy copies on written request.\nDisclosure required by law is permitted after notice where possible.\nAmendments must be in writing and signed by both parties.',
  sale_purchase: 'SALE AND PURCHASE AGREEMENT\n\nBetween Example Seller and Example Buyer.\nThe assets consist of the equipment listed in Schedule A.\nThe purchase price is RM100,000. A deposit of RM10,000 is payable on signing.\nCompletion is subject to satisfactory due diligence and takes place on 30 April 2027.\nThe seller warrants that title is free of encumbrances.\nThe seller provides warranties as to ownership and working condition.\nIf the seller defaults, the deposit is refunded within fourteen days.\nAmendments must be in writing and signed by both parties.\nDisputes are referred to mediation.',
  general: 'PROJECT MEMORANDUM\n\nThis document records a proposed collaboration between two organisations.\nThe project description and payment terms will be agreed separately.\nA further discussion is planned before any agreement is signed.'
};

const mainTerms = [
  ["landlord","Landlord","text","LANDLORD_1"], ["tenant","Tenant","text","TENANT_1"], ["perspective","Draft for",["tenant","landlord","balanced"],"tenant"],
  ["property","Property address","text","Unit 12-03, Residensi Damai, Kuala Lumpur","wide"], ["monthly_rent","Monthly rent (MYR)","number",1800],
  ["start_date","Start date","date","2027-01-01"], ["duration_months","Duration (months)","number",12], ["payment_day","Payment day (1–28)","number",1]
];
const additionalTerms = [
  ["security_deposit","Security deposit (MYR)","number",3600], ["utility_deposit","Utility deposit (MYR)","number",900],
  ["deposit_return_days","Deposit return (days)","number",30], ["notice_days","Notice period (days)","number",60],
  ["renewal","Renewal option",["true","false"],"true"], ["early_termination","Early termination",["true","false"],"true"],
  ["major_repairs","Major repairs",["landlord","tenant","shared"],"landlord"], ["minor_repairs","Minor repairs",["tenant","landlord","shared"],"tenant"],
  ["subletting_allowed","Subletting",["false","true"],"false"], ["pets_allowed","Pets",["false","true"],"false"]
];
function renderTermInputs(id, definitions) {
  $(id).innerHTML = definitions.map(([key,title,type,value,cls]) => `<label class="${cls || ""}">${title}${Array.isArray(type) ? `<select name="${key}">${type.map(v => `<option value="${v}" ${String(value) === v ? "selected" : ""}>${v === "true" ? "Yes" : v === "false" ? "No" : human(v)}</option>`).join("")}</select>` : `<input name="${key}" type="${type}" value="${escapeHtml(value)}" ${type === "number" ? 'min="0" step="any"' : ""} required>`}</label>`).join("");
}
function termSheet() {
  const data = {agreement_type:"residential_tenancy",jurisdiction:"Malaysia",currency:"MYR",furnished:false,inventory_items:[]};
  for (const [key,,type] of [...mainTerms,...additionalTerms]) {
    const value = $("generationForm").elements.namedItem(key).value;
    data[key] = type === "number" ? Number(value) : Array.isArray(type) && type.includes("true") ? value === "true" : value.trim();
  }
  return data;
}
function invalidateGeneration() { generationRevision++; currentContract = null; $("generationResults").hidden = true; status("generationStatus", ""); }
function renderContract(data) {
  currentContract = data; $("generationResults").hidden = false;
  $("draftText").textContent = data.draft_text;
  $("verificationStatus").textContent = data.verification.passed ? "Terms verified" : "Needs correction";
  $("generationMeta").textContent = `${data.contract_id} · ${(data.verification.summary_metrics.value_match_rate*100).toFixed(0)}% term match · Draft`;
  $("verificationTable").innerHTML = `<table><thead><tr><th>Term</th><th>Requested</th><th>Extracted</th><th>Result</th></tr></thead><tbody>${data.verification.checked_terms.map(t => `<tr><td>${escapeHtml(human(t.field))}</td><td>${escapeHtml(t.requested_value)}</td><td>${escapeHtml(t.extracted_value)}</td><td>${escapeHtml(human(t.status))}</td></tr>`).join("")}</tbody></table>`;
  $("clauseSources").innerHTML = data.selected_clauses.map(c => `<details><summary>${escapeHtml(c.clause_number)} ${escapeHtml(human(c.heading))}</summary><p class="small">${(c.redline?.ops?.length ? c.redline.ops.map(op => `<span class="${op.type === "delete" ? "redline-del" : op.type === "insert" ? "redline-ins" : ""}">${escapeHtml(op.text)}</span>`).join("") : escapeHtml(c.final_text))}</p><p class="small muted">${escapeHtml(c.clause_id)} · ${escapeHtml(c.source)}</p></details>`).join("");
  $("generatedFindings").innerHTML = data.findings.map(f => findingHTML(f, false)).join("");
  $("generatedPerspective").value = data.review_perspective;
  $("approveButton").disabled = !data.approval_eligible; $("signButton").disabled = true;
  $("approvalStatus").textContent = ""; $("reviewerId").value = "";
  document.querySelectorAll("[data-export]").forEach(button => { button.disabled = !data.approval_eligible && ["docx","pdf"].includes(button.dataset.export); });
  $("generationResults").scrollIntoView({behavior:"smooth",block:"start"});
}

document.querySelectorAll("[data-workspace]").forEach(b => b.onclick = () => switchWorkspace(b.dataset.workspace));
document.querySelectorAll("[data-input-mode]").forEach(b => b.onclick = () => setInputMode(b.dataset.inputMode));
document.querySelectorAll("[data-result-tab]").forEach(b => b.onclick = () => switchResultTab(b.dataset.resultTab));
$("documentType").onchange = () => { updateRoles(); invalidateReview(); };
$("perspective").onchange = invalidateReview; $("reviewText").oninput = invalidateReview;
$("reviewFile").onchange = () => {
  invalidateReview(); const file = $("reviewFile").files[0];
  $("fileTitle").textContent = file?.name || "Drop your agreement here";
  $("fileDescription").textContent = file ? `${(file.size/1024).toFixed(0)} KB · Ready to review` : "PDF, scanned PDF, DOCX or TXT · Up to 20 MB";
};
$("fileInputPanel").ondragover = event => {
  event.preventDefault();
  $("fileInputPanel").classList.add("dragging");
};
$("fileInputPanel").ondragleave = () => $("fileInputPanel").classList.remove("dragging");
$("fileInputPanel").ondrop = event => {
  event.preventDefault();
  $("fileInputPanel").classList.remove("dragging");
  if (event.dataTransfer.files.length !== 1) {
    status("reviewStatus", "Drop one agreement at a time.", true);
    return;
  }
  $("reviewFile").files = event.dataTransfer.files;
  $("reviewFile").onchange();
};
$("loadExample").onclick = () => { setInputMode("text"); $("reviewText").value = examples[$("documentType").value] || examples.residential_tenancy; status("reviewStatus", "Example loaded · Synthetic demonstration"); };
$("clearReview").onclick = () => { $("reviewFile").value = ""; $("reviewFile").onchange(); $("reviewText").value = ""; invalidateReview(); };
$("analyseButton").onclick = analyse;
$("findingFilter").onchange = renderFindings;
$("reviewResults").onclick = event => {
  const target = event.target.closest("[data-start], [data-filter]"); if (!target) return;
  if (target.dataset.filter) { $("findingFilter").value = target.dataset.filter; switchResultTab("findings"); renderFindings(); }
  else showEvidence(Number(target.dataset.start), Number(target.dataset.end));
};
$("downloadReview").onclick = () => { if (currentAnalysis) downloadBlob(new Blob([JSON.stringify(currentAnalysis,null,2)], {type:"application/json"}), `${currentAnalysis.analysis_id}.json`); };
renderTermInputs("mainTerms", mainTerms); renderTermInputs("additionalTerms", additionalTerms);
$("generationForm").oninput = invalidateGeneration; $("generationForm").onchange = invalidateGeneration;
$("validateButton").onclick = () => busy("validateButton", "generationStatus", "Checking…", async () => {
  const result = await post("/api/v1/term-sheet/validate", termSheet());
  const notes = [...(result.schema_errors || []), ...(result.contradictions || []).map(c => c.message), ...(result.follow_up_questions || []).map(q => q.question)];
  status("generationStatus", result.valid ? "Terms ready" : notes.map(n => typeof n === "string" ? n : JSON.stringify(n)).join(" ") || "Check the entered terms.", !result.valid);
});
$("generationForm").onsubmit = event => { event.preventDefault(); busy("generateButton", "generationStatus", "Generating…", async () => {
  const revision = generationRevision; status("generationStatus", "Assembling and verifying your draft…");
  const data = await post("/api/v1/contracts/generate", {term_sheet:termSheet(),enable_constrained_editing:true});
  if (revision !== generationRevision) { status("generationStatus", "Terms changed. Generate again."); return; }
  renderContract(data); status("generationStatus", "Draft ready");
}); };
$("generationExports").onclick = event => {
  const button = event.target.closest("[data-export]"); if (!button || !currentContract) return;
  const format = button.dataset.export, contractId = currentContract.contract_id;
  button.disabled = true;
  (async () => {
    try {
      const response = await fetch(`/api/v1/contracts/${contractId}/export?format=${format}`);
      if (!response.ok) throw new Error((await response.json()).detail || "Export failed.");
      downloadBlob(await response.blob(), `${contractId}.${format === "report" ? "md" : format}`);
    } catch (error) { status("generationStatus",error.message,true); } finally { button.disabled = false; }
  })();
};
$("generatedPerspective").onchange = async () => {
  const id = currentContract?.contract_id; if (!id) return;
  try { const result = await post(`/api/v1/contracts/${id}/review`,{perspective:$("generatedPerspective").value}); if (currentContract?.contract_id === id) $("generatedFindings").innerHTML = result.findings.map(f => findingHTML(f,false)).join(""); }
  catch (error) { status("generationStatus",error.message,true); }
};
$("approveButton").onclick = () => busy("approveButton","approvalStatus","Saving…",async () => {
  if (!currentContract) return;
  const reviewer = $("reviewerId").value.trim(); if (reviewer.length < 2) throw new Error("Enter your reviewer name or ID.");
  await post(`/api/v1/contracts/${currentContract.contract_id}/approve`,{reviewer_id:reviewer,notes:"Explicit review recorded via UI"});
  $("signButton").disabled = false; status("approvalStatus",`Review recorded: ${reviewer}`);
});
$("signButton").onclick = () => busy("signButton","approvalStatus","Sending…",async () => {
  if (!currentContract) return;
  const data = await post(`/api/v1/contracts/${currentContract.contract_id}/handoff-signature`,{provider:"mock_esign_my"});
  status("approvalStatus",`Mock envelope ${data.envelope_id} · No real signature request sent`);
});

async function init() {
  try {
    const [health,catalog] = await Promise.all([request("/health"),request("/api/v1/document-types")]);
    profiles = catalog.profiles;
    $("documentType").insertAdjacentHTML("beforeend", profiles.map(p => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.label)}</option>`).join(""));
    $("serviceState").textContent = health.status === "ok" ? "Ready" : "Unavailable"; $("serviceState").classList.toggle("ready",health.status === "ok"); updateRoles();
  } catch (error) { $("serviceState").textContent = "Offline"; status("reviewStatus",error.message,true); }
}
init();
