import { getFirebaseClient, isFirebaseConfigured } from "../services/firebase.js";

const apiBaseUrl = (window.CAMPUSSETU_API_BASE_URL || "").replace(/\/+$/, "");
const workspaces = {
  identity: {
    view: "identityguard",
    path: "identity/reports",
    studentList: "#identity-case-list",
    reviewerPanel: "#identity-reviewer-workspace",
    studentPanel: "#identity-student-workspace",
    queue: "#identity-review-queue",
    roles: ["IT_SECURITY_OFFICER", "SUPER_ADMIN"],
  },
  career: {
    view: "careerguard",
    path: "career/reports",
    studentList: "#career-case-list",
    reviewerPanel: "#career-reviewer-workspace",
    studentPanel: "#career-student-workspace",
    queue: "#career-review-queue",
    roles: ["PLACEMENT_OFFICER", "SUPER_ADMIN"],
  },
  safety: {
    view: "safecampus",
    path: "safety/incidents",
    studentList: "#safety-case-list",
    reviewerPanel: "#safety-reviewer-workspace",
    studentPanel: "#safety-student-workspace",
    queue: "#safety-review-queue",
    roles: ["CAMPUS_SECURITY", "SUPER_ADMIN"],
  },
};
const selectedCases = { identity: null, career: null, safety: null };
const knownEvidenceTypes = new Set(["identity", "career", "safety"]);

function currentRole() {
  return window.CAMPUSSETU_CURRENT_USER?.role || "";
}

function readableStatus(value) {
  return String(value || "UNKNOWN").replaceAll("_", " ").toLocaleLowerCase();
}

function setMessage(selector, message, kind = "info") {
  const node = document.querySelector(selector);
  if (!node) return;
  node.textContent = message;
  node.dataset.kind = kind;
}

async function authenticatedFetch(path, options = {}) {
  if (!isFirebaseConfigured()) {
    throw new Error("Firebase sign-in is not configured. No report or evidence was saved.");
  }
  const { auth } = await getFirebaseClient();
  const user = auth.currentUser;
  if (!user) throw new Error("Sign in with your campus account before using this private workspace.");
  const token = await user.getIdToken();
  const response = await fetch(`${apiBaseUrl}/api/v1/${path}`, {
    ...options,
    headers: {
      Authorization: `Bearer ${token}`,
      ...(options.headers || {}),
    },
  });
  if (!response.ok) {
    let message = `The campus service returned ${response.status}. No successful action is confirmed.`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") message = body.detail;
    } catch (error) {
      console.error("Could not read the campus service error response.", error);
    }
    throw new Error(message);
  }
  return response;
}

async function requestJson(path, options) {
  const response = await authenticatedFetch(path, options);
  return response.json();
}

function validateEvidenceFile(file) {
  if (!file) return;
  const extension = file.name.split(".").pop()?.toLocaleLowerCase();
  if (file.size > 10 * 1024 * 1024) throw new Error("Evidence files must be 10 MB or smaller.");
  if (!["pdf", "png", "jpg", "jpeg", "txt", "eml"].includes(extension || "")) {
    throw new Error("Choose a PDF, PNG, JPEG, TXT, or EML file.");
  }
}

async function uploadCaseEvidence(workspace, caseId, file) {
  return requestJson(
    `evidence/cases/${workspace}/${encodeURIComponent(caseId)}/files`,
    {
      method: "POST",
      headers: {
        "Content-Type": file.type || "application/octet-stream",
        "X-File-Name": encodeURIComponent(file.name),
      },
      body: file,
    },
  );
}

function caseLabel(item) {
  return `${item.summary || item.company || item.incidentType || "Case"} · ${item.id}`;
}

function buildCaseButton(item, workspace, isReviewQueue) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "secure-case-row";
  const copy = document.createElement("span");
  const title = document.createElement("strong");
  title.textContent = caseLabel(item);
  const meta = document.createElement("small");
  meta.textContent = `${item.id} · ${readableStatus(item.status)}${item.decision ? ` · ${readableStatus(item.decision)}` : ""}`;
  copy.append(title, meta);
  const status = document.createElement("span");
  status.className = "secure-case-status";
  status.textContent = readableStatus(item.status);
  button.append(copy, status);
  button.addEventListener("click", () => {
    if (isReviewQueue) {
      selectedCases[workspace] = item;
      showReviewDetail(workspace, item);
    } else {
      document.querySelectorAll(".secure-case-row").forEach((row) => row.classList.toggle("selected", row === button));
    }
    if (workspace === "safety" && !isReviewQueue) void loadSafetyHistory(item.id);
  });
  return button;
}

function renderCases(workspace, cases, role) {
  const config = workspaces[workspace];
  const isReviewer = config.roles.includes(role);
  const target = document.querySelector(isReviewer ? config.queue : config.studentList);
  target.replaceChildren();
  if (cases.length === 0) {
    const empty = document.createElement("p");
    empty.className = "secure-empty";
    empty.textContent = isReviewer
      ? "No cases are currently in this authorized review queue."
      : "You have no reports in this workspace yet.";
    target.append(empty);
  } else {
    cases.forEach((item) => target.append(buildCaseButton(item, workspace, isReviewer)));
  }
}

async function loadWorkspace(workspace) {
  const config = workspaces[workspace];
  const user = window.CAMPUSSETU_CURRENT_USER;
  const role = user?.role || "";
  const isReviewer = config.roles.includes(role);
  const isStudent = role === "STUDENT";
  document.querySelector(config.studentPanel).hidden = isReviewer;
  document.querySelector(config.reviewerPanel).hidden = !isReviewer;

  if (!isStudent && !isReviewer) {
    const message = isFirebaseConfigured()
      ? "Sign in with a student account or the staff role assigned to this service."
      : "Configure Firebase sign-in to submit reports. Preview submissions are disabled to protect sensitive information.";
    const list = document.querySelector(config.studentList);
    if (list) list.textContent = message;
    if (role) {
      document.querySelector(`${config.studentPanel} button[type="submit"]`).disabled = true;
      const formStatus = {
        identity: "#identity-form-status",
        career: "#career-form-status",
        safety: "#safety-form-status",
      }[workspace];
      setMessage(formStatus, message, "error");
    }
    return;
  }
  const formButton = document.querySelector(`${config.studentPanel} button[type="submit"]`);
  if (formButton) formButton.disabled = false;

  const targetSelector = isReviewer ? config.queue : config.studentList;
  document.querySelector(targetSelector).textContent = "Loading cases…";
  try {
    const cases = await requestJson(config.path);
    renderCases(workspace, cases, role);
  } catch (error) {
    document.querySelector(targetSelector).textContent = error instanceof Error ? error.message : "Cases could not be loaded.";
  }
}

function showReviewDetail(workspace, item) {
  const prefix = workspace === "identity" ? "identity" : workspace;
  document.querySelector(`#${prefix}-review-detail`).hidden = false;
  document.querySelector(`#${prefix}-selected-title`).textContent = caseLabel(item);
  const context = workspace === "identity"
    ? [`Concern: ${readableStatus(item.reportType)}`, `Reported identifier: ${item.reportedIdentifier}`]
    : workspace === "career"
      ? [
          `Company: ${item.company}`,
          `Recruiter: ${item.recruiter || "Not provided"}`,
          `Role: ${item.jobTitle}`,
          `Contact: ${item.contact || "Not provided"}`,
          ...(item.reviewHints || []),
        ]
      : [`Type: ${readableStatus(item.incidentType)}`, `Location: ${item.location}`];
  document.querySelector(`#${prefix}-selected-details`).textContent = [...context, item.details || ""].filter(Boolean).join("\n");
  if (workspace === "safety") return;
  document.querySelector(`#${prefix}-review-status`).value = item.status === "CLOSED" ? "CLOSED" : "IN_REVIEW";
  document.querySelector(`#${prefix}-review-decision`).value = item.decision || "UNDETERMINED";
  document.querySelector(`#${prefix}-review-findings`).value = item.findings || "";
}

function bindReportForm(workspace, selector, endpoint, payloadFactory, statusSelector, evidenceSelector) {
  const form = document.querySelector(selector);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    setMessage(statusSelector, "Submitting securely…");
    try {
      const evidenceFile = evidenceSelector ? document.querySelector(evidenceSelector).files[0] : null;
      validateEvidenceFile(evidenceFile);
      const result = await requestJson(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payloadFactory()),
      });
      let uploadError = "";
      if (evidenceFile) {
        try {
          await uploadCaseEvidence(workspace, result.id, evidenceFile);
        } catch (error) {
          uploadError = error instanceof Error ? ` The case was accepted, but its attachment was not uploaded: ${error.message}` : " The case was accepted, but its attachment was not uploaded.";
        }
      }
      form.reset();
      if (workspace === "career") updateCareerHints();
      const confirmation = workspace === "safety"
        ? `Report ${result.id} was accepted as received. No responder has acknowledged it yet.`
        : `Report ${result.id} was accepted for human review.`;
      setMessage(statusSelector, `${confirmation}${uploadError}`, uploadError ? "error" : "success");
      await loadWorkspace(workspace);
      if (evidenceFile) await loadEvidenceCases();
    } catch (error) {
      setMessage(statusSelector, error instanceof Error ? error.message : "The report could not be submitted.", "error");
    } finally {
      button.disabled = false;
    }
  });
}

function updateCareerHints() {
  const text = `${document.querySelector("#career-summary").value} ${document.querySelector("#career-details").value}`.toLocaleLowerCase();
  const hints = [];
  if (["application fee", "processing fee", "pay upfront", "send money"].some((word) => text.includes(word))) {
    hints.push("A payment request is mentioned; verify it with the placement office using a known channel.");
  }
  if (["urgent", "immediately", "within one hour", "today only"].some((word) => text.includes(word))) {
    hints.push("Urgency language is mentioned; pause and verify the offer through an official channel.");
  }
  document.querySelector("#career-rule-hints").textContent = hints.length
    ? `${hints.join(" ")} These local hints do not assess the company.`
    : "Local hints only; no employer lookup or automatic verdict.";
}

function reviewPayload(workspace) {
  if (workspace === "safety") {
    return {
      caseId: selectedCases.safety?.id,
      action: document.querySelector("#safety-action").value,
      acknowledgement: document.querySelector("#safety-acknowledgement").value.trim(),
      resolution: document.querySelector("#safety-resolution").value.trim(),
      reason: document.querySelector("#safety-review-reason").value.trim(),
    };
  }
  const prefix = workspace;
  return {
    caseId: selectedCases[workspace]?.id,
    status: document.querySelector(`#${prefix}-review-status`).value,
    decision: document.querySelector(`#${prefix}-review-decision`).value,
    findings: document.querySelector(`#${prefix}-review-findings`).value.trim(),
    reason: document.querySelector(`#${prefix}-review-reason`).value.trim(),
  };
}

function bindReviewAction(workspace, endpoint, buttonSelector, messageSelector) {
  document.querySelector(buttonSelector).addEventListener("click", async (event) => {
    const button = event.currentTarget;
    const selected = selectedCases[workspace];
    if (!selected) {
      setMessage(messageSelector, "Select a case before recording a review.", "error");
      return;
    }
    button.disabled = true;
    setMessage(messageSelector, "Saving the staff decision and audit event…");
    try {
      const result = await requestJson(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(reviewPayload(workspace)),
      });
      selectedCases[workspace] = result;
      setMessage(messageSelector, "The review update was saved.", "success");
      await loadWorkspace(workspace);
      showReviewDetail(workspace, result);
    } catch (error) {
      setMessage(messageSelector, error instanceof Error ? error.message : "The review update could not be saved.", "error");
    } finally {
      button.disabled = false;
    }
  });
}

async function loadSafetyHistory(caseId) {
  const statusNode = document.querySelector("#safety-form-status");
  try {
    const history = await requestJson(`safety/incidents/${encodeURIComponent(caseId)}/history`);
    const updates = history.map((event) => `${readableStatus(event.action)} · ${event.reason || event.newStatus || "Recorded"}`);
    setMessage(statusNode, updates.length ? `Follow-up history: ${updates.join(" | ")}` : "No follow-up events recorded yet.");
  } catch (error) {
    setMessage(statusNode, error instanceof Error ? error.message : "Incident history could not be loaded.", "error");
  }
}

function buildEvidenceCaseOptions(cases) {
  const uploadSelect = document.querySelector("#evidence-case-id");
  const recordSelect = document.querySelector("#evidence-record-case");
  const options = [new Option("Choose a case", "")];
  cases.forEach(({ workspace, item }) => {
    options.push(new Option(`${workspace.toUpperCase()} · ${caseLabel(item)}`, `${workspace}:${item.id}`));
  });
  uploadSelect.replaceChildren(...options.map((option) => option.cloneNode(true)));
  recordSelect.replaceChildren(...options.map((option) => option.cloneNode(true)));
  document.querySelector("#evidence-record-list").replaceChildren(
    Object.assign(document.createElement("p"), {
      className: "secure-empty",
      textContent: cases.length ? "Choose a case to load its authorized evidence records." : "No cases are available to attach evidence to.",
    }),
  );
}

async function loadEvidenceCases() {
  const select = document.querySelector("#evidence-case-id");
  select.replaceChildren(new Option("Loading authorized cases…", ""));
  const role = currentRole();
  const accessible = Object.entries(workspaces).filter(([, config]) => role === "STUDENT" || config.roles.includes(role));
  if (!accessible.length) {
    select.replaceChildren(new Option("Sign in with an authorized account", ""));
    return;
  }
  const allCases = [];
  const errors = [];
  for (const [workspace, config] of accessible) {
    try {
      const items = await requestJson(config.path);
      items.forEach((item) => allCases.push({ workspace, item }));
    } catch (error) {
      errors.push(error instanceof Error ? error.message : `${workspace} cases unavailable.`);
    }
  }
  buildEvidenceCaseOptions(allCases);
  if (errors.length) setMessage("#evidence-form-status", errors.join(" "), "error");
}

async function loadEvidenceRecords(value) {
  const list = document.querySelector("#evidence-record-list");
  list.textContent = "Loading evidence records…";
  if (!value) {
    list.textContent = "Choose a case to load its authorized evidence records.";
    return;
  }
  const [workspace, caseId] = value.split(":", 2);
  try {
    const records = await requestJson(`evidence/cases/${workspace}/${encodeURIComponent(caseId)}`);
    list.replaceChildren();
    if (!records.length) {
      list.textContent = "No evidence is attached to this case.";
      return;
    }
    records.forEach((record) => {
      const row = document.createElement("article");
      row.className = "secure-evidence-row";
      const title = document.createElement("strong");
      title.textContent = record.fileName;
      const details = document.createElement("small");
      details.textContent = `${record.sizeBytes} bytes · SHA-256 ${record.sha256}`;
      const actions = document.createElement("div");
      actions.className = "secure-evidence-actions";
      const download = document.createElement("button");
      download.type = "button";
      download.textContent = "Download";
      download.addEventListener("click", () => void downloadEvidence(record));
      const verify = document.createElement("button");
      verify.type = "button";
      verify.textContent = "Verify hash";
      verify.addEventListener("click", () => void verifyEvidence(record.id));
      actions.append(download, verify);
      row.append(title, details, actions);
      list.append(row);
    });
  } catch (error) {
    list.textContent = error instanceof Error ? error.message : "Evidence records could not be loaded.";
  }
}

async function downloadEvidence(record) {
  try {
    const response = await authenticatedFetch(`evidence/${encodeURIComponent(record.id)}/download`);
    const blob = await response.blob();
    const objectUrl = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = record.fileName;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
    setMessage("#evidence-integrity-status", "Private download completed and access was audited.", "success");
  } catch (error) {
    setMessage("#evidence-integrity-status", error instanceof Error ? error.message : "Download failed.", "error");
  }
}

async function verifyEvidence(evidenceId) {
  try {
    const result = await requestJson(`evidence/${encodeURIComponent(evidenceId)}/verify`);
    setMessage("#evidence-integrity-status", `${result.integrityMatches ? "Hash matches." : "Hash mismatch detected."} ${result.note}`, result.integrityMatches ? "success" : "error");
  } catch (error) {
    setMessage("#evidence-integrity-status", error instanceof Error ? error.message : "Integrity verification failed.", "error");
  }
}

document.querySelector("#identity-report-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector('button[type="submit"]');
  const evidenceFile = document.querySelector("#identity-evidence").files[0];
  button.disabled = true;
  setMessage("#identity-form-status", "Submitting securely…");
  try {
    validateEvidenceFile(evidenceFile);
    const result = await requestJson("identity/reports", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        reportType: document.querySelector("#identity-report-type").value,
        reportedIdentifier: document.querySelector("#identity-identifier").value.trim(),
        summary: document.querySelector("#identity-summary").value.trim(),
        details: document.querySelector("#identity-details").value.trim(),
      }),
    });
    let uploadError = "";
    if (evidenceFile) {
      try {
        await uploadCaseEvidence("identity", result.id, evidenceFile);
      } catch (error) {
        uploadError = error instanceof Error ? ` The case was accepted, but its attachment was not uploaded: ${error.message}` : " The case was accepted, but its attachment was not uploaded.";
      }
    }
    form.reset();
    setMessage("#identity-form-status", `Report ${result.id} was accepted for human review.${uploadError}`, uploadError ? "error" : "success");
    await loadWorkspace("identity");
    if (evidenceFile) await loadEvidenceCases();
  } catch (error) {
    setMessage("#identity-form-status", error instanceof Error ? error.message : "The report could not be submitted.", "error");
  } finally {
    button.disabled = false;
  }
});

bindReportForm("career", "#career-report-form", "career/reports", () => ({
  company: document.querySelector("#career-company").value.trim(),
  recruiter: document.querySelector("#career-recruiter").value.trim(),
  jobTitle: document.querySelector("#career-job-title").value.trim(),
  contact: document.querySelector("#career-contact").value.trim(),
  summary: document.querySelector("#career-summary").value.trim(),
  details: document.querySelector("#career-details").value.trim(),
}), "#career-form-status", "#career-evidence");
bindReportForm("safety", "#safety-incident-form", "safety/incidents", () => ({
  incidentType: document.querySelector("#safety-category").value,
  location: document.querySelector("#safety-location").value.trim(),
  description: document.querySelector("#safety-details").value.trim(),
}), "#safety-form-status", "#safety-evidence");

document.querySelector("#career-summary").addEventListener("input", updateCareerHints);
document.querySelector("#career-details").addEventListener("input", updateCareerHints);
bindReviewAction("identity", "identity/review", "#identity-review-submit", "#identity-review-status-message");
bindReviewAction("career", "career/review", "#career-review-submit", "#career-review-status-message");
bindReviewAction("safety", "safety/respond", "#safety-review-submit", "#safety-review-status");

document.querySelector("#evidence-case-type").addEventListener("change", (event) => {
  const matchingOption = [...document.querySelector("#evidence-case-id").options].find((option) =>
    option.value.startsWith(`${event.currentTarget.value}:`),
  );
  document.querySelector("#evidence-case-id").value = matchingOption?.value || "";
});
document.querySelector("#evidence-case-id").addEventListener("change", (event) => {
  const [workspace] = event.currentTarget.value.split(":", 1);
  if (knownEvidenceTypes.has(workspace)) document.querySelector("#evidence-case-type").value = workspace;
});
document.querySelector("#evidence-record-case").addEventListener("change", (event) => void loadEvidenceRecords(event.currentTarget.value));
document.querySelector("#evidence-file").addEventListener("change", (event) => {
  const file = event.currentTarget.files[0];
  document.querySelector("#evidence-file-label").textContent = file
    ? `${file.name} · ${(file.size / 1024 / 1024).toFixed(2)} MB · selected locally`
    : "File stays on this device until you submit. Upload requires configured private campus storage.";
});
document.querySelector("#evidence-upload-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const file = document.querySelector("#evidence-file").files[0];
  const selectedCase = document.querySelector("#evidence-case-id").value;
  const [workspace, caseId] = selectedCase.split(":", 2);
  if (!file || !knownEvidenceTypes.has(workspace) || !caseId) {
    setMessage("#evidence-form-status", "Choose a case and a supported evidence file.", "error");
    return;
  }
  try {
    validateEvidenceFile(file);
  } catch (error) {
    setMessage("#evidence-form-status", error instanceof Error ? error.message : "The file is not supported.", "error");
    return;
  }
  const button = form.querySelector('button[type="submit"]');
  button.disabled = true;
  setMessage("#evidence-form-status", "Uploading to private storage…");
  try {
    const result = await uploadCaseEvidence(workspace, caseId, file);
    form.reset();
    document.querySelector("#evidence-file-label").textContent = "File uploaded; access is restricted to this case.";
    document.querySelector("#evidence-record-case").value = selectedCase;
    setMessage("#evidence-form-status", `Evidence ${result.id} stored with SHA-256 ${result.sha256}.`, "success");
    await loadEvidenceRecords(selectedCase);
  } catch (error) {
    setMessage("#evidence-form-status", error instanceof Error ? error.message : "Evidence upload failed.", "error");
  } finally {
    button.disabled = false;
  }
});

window.addEventListener("campussetu:view-change", (event) => {
  const workspace = Object.keys(workspaces).find((key) => workspaces[key].view === event.detail?.view);
  if (workspace) void loadWorkspace(workspace);
  if (event.detail?.view === "evidencevault") void loadEvidenceCases();
});
