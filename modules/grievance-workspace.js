import { getFirebaseClient, isFirebaseConfigured } from "../services/firebase.js";

const apiBaseUrl = (window.CAMPUSSETU_API_BASE_URL || "").replace(/\/+$/, "");
const reviewerRoles = new Set(["DEPARTMENT_OFFICER", "HOD", "DEAN", "GRIEVANCE_COMMITTEE", "SUPER_ADMIN"]);
const transitions = {
  SUBMITTED: ["INITIAL_REVIEW"],
  INITIAL_REVIEW: ["ASSIGNED", "UNDER_INVESTIGATION"],
  ASSIGNED: ["UNDER_INVESTIGATION", "REOPENED"],
  UNDER_INVESTIGATION: ["ACTION_TAKEN", "REOPENED"],
  ACTION_TAKEN: ["RESOLUTION_PROPOSED", "UNDER_INVESTIGATION"],
  RESOLUTION_PROPOSED: ["CLOSED", "REOPENED", "APPEALED"],
  CLOSED: ["REOPENED", "APPEALED"],
  REOPENED: ["ASSIGNED", "UNDER_INVESTIGATION"],
  APPEALED: ["UNDER_INVESTIGATION", "RESOLUTION_PROPOSED"],
};
const categoryLabels = {
  ACADEMIC: "Learning & academics",
  ADMINISTRATION: "Administration",
  FINANCE: "Fees & finance",
  HOSTEL: "Hostel & living",
  INFRASTRUCTURE: "Facilities",
  IT: "Digital access",
  LIBRARY: "Library",
  TRANSPORT: "Getting around",
  ACCESSIBILITY: "Accessibility",
  STUDENT_WELFARE: "Student welfare",
  SOCIAL_CONCERNS: "Social concerns",
  OTHER: "Other",
};
const categoryValues = {
  "Learning & academics": "ACADEMIC",
  Administration: "ADMINISTRATION",
  "Fees & finance": "FINANCE",
  "Hostel & living": "HOSTEL",
  Facilities: "INFRASTRUCTURE",
  "Digital access": "IT",
  Library: "LIBRARY",
  "Getting around": "TRANSPORT",
  Accessibility: "ACCESSIBILITY",
  "Student welfare": "STUDENT_WELFARE",
  "Social concerns": "SOCIAL_CONCERNS",
  "Safety concern": "SOCIAL_CONCERNS",
  Other: "OTHER",
  "Not sure yet": "OTHER",
};
let selectedCase = null;
let currentRole = "";
let assignableStaff = [];
let authGeneration = 0;

function setMessage(selector, message, kind = "info") {
  const node = document.querySelector(selector);
  if (!node) return;
  node.textContent = message;
  node.dataset.kind = kind;
}

async function loadAssignees(generation = authGeneration) {
  try {
    const staff = await requestJson("grievances/assignees");
    if (generation !== authGeneration || currentRole !== "GRIEVANCE_COMMITTEE") return;
    assignableStaff = staff;
    if (selectedCase) configureStatusControls(selectedCase);
  } catch (error) {
    if (generation !== authGeneration) return;
    assignableStaff = [];
    setMessage("#grievance-queue-status", error instanceof Error ? error.message : "Eligible campus reviewers could not be loaded.", "error");
  }
}

function updatePreviewNotice(user) {
  const notice = document.querySelector("#preview-notice-copy");
  const strong = document.createElement("strong");
  if (user?.role === "STUDENT") {
    strong.textContent = "Connected account. ";
    notice.replaceChildren(strong, document.createTextNode("General grievances use the authenticated campus service; dashboard examples remain illustrative."));
  } else if (reviewerRoles.has(user?.role)) {
    strong.textContent = "Staff workspace. ";
    notice.replaceChildren(strong, document.createTextNode("The grievance desk is role-restricted; other dashboard examples are not live campus data."));
  } else {
    strong.textContent = "Preview workspace. ";
    notice.replaceChildren(strong, document.createTextNode("Example cases are illustrative. General demo reports stay in this browser; protected submissions require configured Firebase sign-in."));
  }
}

function statusLabel(status) {
  return String(status || "UNKNOWN").replaceAll("_", " ").toLocaleLowerCase()
    .replace(/\b\w/g, (letter) => letter.toLocaleUpperCase());
}

function dateLabel(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Time not available" : date.toLocaleString();
}

function mapCase(item) {
  return {
    ...item,
    caseId: item.id,
    description: item.details,
    category: categoryLabels[item.category] || item.category,
    status: statusLabel(item.status),
    date: dateLabel(item.createdAt),
    symbol: "✳",
  };
}

async function authenticatedFetch(path, options = {}) {
  if (!isFirebaseConfigured()) {
    throw new Error("Firebase sign-in is not configured. No grievance was saved.");
  }
  const { auth } = await getFirebaseClient();
  const user = auth.currentUser;
  if (!user) throw new Error("Sign in with your verified campus account before submitting or tracking a grievance.");
  const response = await fetch(`${apiBaseUrl}/api/v1/${path}`, {
    ...options,
    headers: {
      Authorization: `Bearer ${await user.getIdToken()}`,
      ...(options.headers || {}),
    },
  });
  if (!response.ok) {
    let message = `The campus service returned ${response.status}. No successful action is confirmed.`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") message = body.detail;
    } catch (error) {
      console.error("Could not read the grievance service error response.", error);
    }
    throw new Error(message);
  }
  return response;
}

async function requestJson(path, options) {
  const response = await authenticatedFetch(path, options);
  return response.json();
}

async function loadStudentGrievances(generation = authGeneration) {
  setMessage("#grievance-list-status", "Loading your campus submissions…");
  try {
    const cases = await requestJson("grievances");
    if (generation !== authGeneration || currentRole !== "STUDENT") return;
    window.CAMPUSSETU_GRIEVANCES = cases.map(mapCase);
    window.CAMPUSSETU_RENDER_REPORTS?.();
    setMessage("#grievance-list-status", cases.length ? "" : "No campus grievances have been submitted from this account yet.");
  } catch (error) {
    if (generation !== authGeneration) return;
    setMessage("#grievance-list-status", error instanceof Error ? error.message : "Your grievances could not be loaded.", "error");
  }
}

function renderQueue(cases) {
  const queue = document.querySelector("#grievance-review-queue");
  queue.replaceChildren();
  document.querySelector("#grievance-queue-count").textContent = `${cases.length} case${cases.length === 1 ? "" : "s"}`;
  if (cases.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "There are no grievances in the review queue.";
    queue.append(empty);
    return;
  }
  for (const item of cases) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "secure-case-row";
    button.setAttribute("aria-pressed", String(selectedCase?.id === item.id));
    const copy = document.createElement("span");
    const title = document.createElement("strong");
    title.textContent = item.title;
    const meta = document.createElement("small");
    meta.textContent = `${item.id} · ${categoryLabels[item.category] || item.category} · ${item.location} · ${statusLabel(item.status)}`;
    copy.append(title, meta);
    const mode = document.createElement("span");
    mode.className = "secure-case-status";
    mode.textContent = statusLabel(item.identityMode);
    button.append(copy, mode);
    button.addEventListener("click", () => selectCase(item));
    queue.append(button);
  }
}

function assigneesFor(item) {
  if (item.category === "SOCIAL_CONCERNS" || item.category === "STUDENT_WELFARE") {
    return assignableStaff.filter((staff) => staff.role === "GRIEVANCE_COMMITTEE");
  }
  return assignableStaff;
}

function configureStatusControls(item) {
  const statusSelect = document.querySelector("#grievance-status");
  const options = transitions[item.status] || [];
  statusSelect.replaceChildren(...options.map((status) => {
    const option = document.createElement("option");
    option.value = status;
    option.textContent = statusLabel(status);
    return option;
  }));
  statusSelect.disabled = options.length === 0;
  const assigneeWrap = document.querySelector("#grievance-assignee-wrap");
  const assigneeSelect = document.querySelector("#grievance-assignee");
  const canAssign = currentRole === "GRIEVANCE_COMMITTEE" && options.includes("ASSIGNED");
  const candidates = assigneesFor(item);
  assigneeWrap.hidden = !canAssign;
  assigneeSelect.replaceChildren();
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = candidates.length ? "Select a reviewer" : "No eligible campus staff profiles";
  assigneeSelect.append(placeholder);
  for (const staff of candidates) {
    const option = document.createElement("option");
    option.value = staff.id;
    option.textContent = `${staff.name} · ${statusLabel(staff.role)}${staff.department ? ` · ${staff.department}` : ""}`;
    assigneeSelect.append(option);
  }
  assigneeSelect.disabled = !canAssign || candidates.length === 0;
  document.querySelector("#grievance-update-message").disabled = options.length === 0;
  document.querySelector("#grievance-update-button").disabled = options.length === 0;
}

function clearSelectedCase() {
  selectedCase = null;
  document.querySelector("#grievance-detail-title").textContent = "Select a grievance";
  document.querySelector("#grievance-detail-copy").textContent = "No case selected.";
  document.querySelector("#grievance-identity-summary").textContent = "";
  document.querySelector("#grievance-identity-button").hidden = true;
  document.querySelector("#grievance-status").replaceChildren();
  document.querySelector("#grievance-status").disabled = true;
  document.querySelector("#grievance-assignee-wrap").hidden = true;
  document.querySelector("#grievance-assignee").replaceChildren();
  document.querySelector("#grievance-assignee").disabled = true;
  document.querySelector("#grievance-update-message").value = "";
  document.querySelector("#grievance-update-message").disabled = true;
  document.querySelector("#grievance-update-button").disabled = true;
  setMessage("#grievance-review-status", "");
}

function clearReviewWorkspace() {
  assignableStaff = [];
  document.querySelector("#grievance-review-queue").replaceChildren();
  document.querySelector("#grievance-queue-count").textContent = "0 cases";
  clearSelectedCase();
  const historyDialog = document.querySelector("#grievance-history-dialog");
  if (historyDialog.open) historyDialog.close();
  document.querySelector("#grievance-history-list").replaceChildren();
  document.querySelector("#grievance-history-case").textContent = "";
  setMessage("#grievance-history-status", "");
  setMessage("#grievance-queue-status", "");
}

function selectCase(item) {
  selectedCase = item;
  document.querySelector("#grievance-detail-title").textContent = item.title;
  document.querySelector("#grievance-detail-copy").textContent =
    `${item.id} · ${statusLabel(item.status)} · ${categoryLabels[item.category] || item.category} · ${item.location}\n\n${item.details}\n\nStudent update: ${item.statusMessage || "No update yet."}`;
  document.querySelector("#grievance-identity-summary").textContent =
    `Identity mode: ${statusLabel(item.identityMode)}. Student account details are not included in this queue.`;

  const identityButton = document.querySelector("#grievance-identity-button");
  identityButton.hidden = currentRole !== "GRIEVANCE_COMMITTEE" || item.identityMode === "ANONYMOUS";
  identityButton.disabled = false;
  document.querySelector("#grievance-review-status").textContent = "";
  document.querySelector("#grievance-update-message").value = "";
  configureStatusControls(item);
  void loadReviewQueue();
}

async function loadReviewQueue(generation = authGeneration) {
  setMessage("#grievance-queue-status", "Refreshing the authorized review queue…");
  try {
    const cases = await requestJson("grievances");
    if (generation !== authGeneration || !reviewerRoles.has(currentRole)) return;
    const selectedId = selectedCase?.id;
    renderQueue(cases);
    if (selectedId) {
      const latest = cases.find((item) => item.id === selectedId);
      if (latest) {
        selectedCase = latest;
        document.querySelector("#grievance-detail-title").textContent = latest.title;
        document.querySelector("#grievance-detail-copy").textContent =
          `${latest.id} · ${statusLabel(latest.status)} · ${categoryLabels[latest.category] || latest.category} · ${latest.location}\n\n${latest.details}\n\nStudent update: ${latest.statusMessage || "No update yet."}`;
        document.querySelector("#grievance-identity-summary").textContent =
          `Identity mode: ${statusLabel(latest.identityMode)}. Student account details are not included in this queue.`;
        const identityButton = document.querySelector("#grievance-identity-button");
        identityButton.hidden = currentRole !== "GRIEVANCE_COMMITTEE" || latest.identityMode === "ANONYMOUS";
        configureStatusControls(latest);
      } else {
        clearSelectedCase();
      }
    }
    setMessage("#grievance-queue-status", "");
  } catch (error) {
    if (generation !== authGeneration) return;
    setMessage("#grievance-queue-status", error instanceof Error ? error.message : "The grievance queue could not be loaded.", "error");
  }
}

async function showGrievanceHistory(item) {
  const generation = authGeneration;
  const dialog = document.querySelector("#grievance-history-dialog");
  const list = document.querySelector("#grievance-history-list");
  document.querySelector("#grievance-history-case").textContent = `${item.title} · ${item.id}`;
  list.replaceChildren();
  setMessage("#grievance-history-status", "Loading status history…");
  if (!dialog.open) dialog.showModal();
  try {
    const history = await requestJson(`grievances/${encodeURIComponent(item.id)}/history`);
    if (generation !== authGeneration || currentRole !== "STUDENT") return;
    list.replaceChildren(...history.map((event) => {
      const entry = document.createElement("li");
      const title = document.createElement("strong");
      title.textContent = statusLabel(event.status);
      const message = document.createElement("span");
      message.textContent = ` — ${event.message}`;
      const date = document.createElement("small");
      date.textContent = `${dateLabel(event.createdAt)} · ${statusLabel(event.actorRole)}`;
      entry.append(title, message, date);
      return entry;
    }));
    setMessage("#grievance-history-status", history.length ? "" : "No status events are available yet.");
  } catch (error) {
    if (generation !== authGeneration) return;
    setMessage("#grievance-history-status", error instanceof Error ? error.message : "The status history could not be loaded.", "error");
  }
}

window.CAMPUSSETU_SUBMIT_GRIEVANCE = async (formData) => {
  const reporterId = window.CAMPUSSETU_CURRENT_USER?.uid;
  if (currentRole !== "STUDENT" || !reporterId) {
    throw new Error("A signed-in student account is required. No grievance was saved.");
  }
  if (document.querySelector("#report-evidence").files.length > 0) {
    throw new Error("Secure evidence upload is not enabled for general grievances yet. Remove the file; it was not uploaded.");
  }
  const categoryLabel = String(formData.get("category") || "Not sure yet");
  const location = String(formData.get("location") || "Choose a place");
  const created = await requestJson("grievances", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: String(formData.get("title") || ""),
      details: String(formData.get("description") || ""),
      category: categoryValues[categoryLabel] || "OTHER",
      location: location === "Choose a place" || location === "Somewhere else" ? "Not specified" : location,
      identityMode: String(formData.get("privacy") || "Confidential").toLocaleUpperCase(),
    }),
  });
  if (window.CAMPUSSETU_CURRENT_USER?.uid !== reporterId) {
    throw new Error("The request may have been accepted, but the signed-in account changed. Sign back in as the submitting student and check My reports before retrying.");
  }
  const mapped = mapCase(created);
  window.CAMPUSSETU_GRIEVANCES = [mapped, ...(window.CAMPUSSETU_GRIEVANCES || []).filter((item) => item.id !== mapped.id)];
  window.CAMPUSSETU_RENDER_REPORTS?.();
  return mapped;
};

window.CAMPUSSETU_OPEN_GRIEVANCE = showGrievanceHistory;

document.querySelector("#grievance-update-button").addEventListener("click", async () => {
  if (!selectedCase) return;
  const nextStatus = document.querySelector("#grievance-status").value;
  const message = document.querySelector("#grievance-update-message").value.trim();
  if (!message) {
    setMessage("#grievance-review-status", "Add a clear update for the student before saving.", "error");
    return;
  }
  const payload = { status: nextStatus, message };
  if (nextStatus === "ASSIGNED") {
    payload.assignedTo = document.querySelector("#grievance-assignee").value;
    if (!payload.assignedTo) {
      setMessage("#grievance-review-status", "Choose an authorized staff reviewer before assigning this case.", "error");
      return;
    }
  }
  const button = document.querySelector("#grievance-update-button");
  const generation = authGeneration;
  const caseId = selectedCase.id;
  button.disabled = true;
  setMessage("#grievance-review-status", "Saving the status and audit update…");
  try {
    await requestJson(`grievances/${encodeURIComponent(caseId)}/status`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (generation !== authGeneration) return;
    setMessage("#grievance-review-status", "Status update saved.", "success");
    await loadReviewQueue(generation);
  } catch (error) {
    if (generation !== authGeneration) return;
    setMessage("#grievance-review-status", error instanceof Error ? error.message : "The status update could not be saved.", "error");
  } finally {
    if (generation === authGeneration) button.disabled = false;
  }
});

document.querySelector("#grievance-status").addEventListener("change", (event) => {
  if (!selectedCase) return;
  const assigneeWrap = document.querySelector("#grievance-assignee-wrap");
  const shouldShow = currentRole === "GRIEVANCE_COMMITTEE" && event.currentTarget.value === "ASSIGNED";
  assigneeWrap.hidden = !shouldShow;
});

document.querySelector("#grievance-identity-button").addEventListener("click", async (event) => {
  if (!selectedCase || currentRole !== "GRIEVANCE_COMMITTEE") return;
  const button = event.currentTarget;
  const generation = authGeneration;
  const caseId = selectedCase.id;
  button.disabled = true;
  setMessage("#grievance-review-status", "Recording restricted identity access…");
  try {
    const identity = await requestJson(`grievances/${encodeURIComponent(caseId)}/identity`);
    if (generation !== authGeneration || currentRole !== "GRIEVANCE_COMMITTEE") return;
    document.querySelector("#grievance-identity-summary").textContent =
      `Identity mode: ${statusLabel(identity.identityMode)} · ${identity.email}. This access has been audited.`;
    setMessage("#grievance-review-status", "Restricted identity access recorded.", "success");
  } catch (error) {
    if (generation !== authGeneration) return;
    setMessage("#grievance-review-status", error instanceof Error ? error.message : "Identity could not be accessed.", "error");
  } finally {
    if (generation === authGeneration) button.disabled = false;
  }
});

document.querySelector("#grievance-history-close").addEventListener("click", () => {
  document.querySelector("#grievance-history-dialog").close();
});

window.addEventListener("campussetu:auth-change", (event) => {
  const user = event.detail?.user;
  authGeneration += 1;
  const nextRole = user?.role || "";
  if (currentRole !== nextRole) {
    const reportDialog = document.querySelector("#report-dialog");
    if (reportDialog.open) reportDialog.close();
    document.querySelector("#report-form").reset();
    document.querySelector("#file-name").textContent = "";
  }
  currentRole = nextRole;
  window.CAMPUSSETU_GRIEVANCES = [];
  clearReviewWorkspace();
  window.CAMPUSSETU_RENDER_REPORTS?.();
  updatePreviewNotice(user);

  const isStudent = currentRole === "STUDENT";
  document.querySelector("#report-form-intro").textContent = isStudent
    ? "Your submission goes to the authenticated campus service. A real submission is confirmed only after the service accepts it."
    : "Use your own words. In preview mode, this stays in this browser and is not sent to campus staff.";
  document.querySelector("#report-privacy-help").textContent = isStudent
    ? "Identified/confidential email is kept separate and can only be retrieved by the grievance committee (audited). Anonymous submissions omit that identity record but remain account-linked for tracking; platform metadata may still identify you. Sensitive social concerns are committee-only."
    : "Preview only. In a connected account, identified/confidential email is separately restricted to the grievance committee. Anonymous reports remain account-linked for tracking and are not metadata-free.";
  document.querySelector("#report-submit-button").innerHTML = isStudent
    ? "Submit to campus <span>↗</span>"
    : "Save in this browser <span>↗</span>";

  if (isStudent) void loadStudentGrievances();
  if (reviewerRoles.has(currentRole)) void loadReviewQueue();
  if (currentRole === "GRIEVANCE_COMMITTEE") void loadAssignees();
});

window.addEventListener("campussetu:view-change", (event) => {
  if (event.detail?.view === "grievances" && reviewerRoles.has(currentRole)) void loadReviewQueue();
});

document.querySelector("#grievance-history-dialog").addEventListener("click", (event) => {
  if (event.target === event.currentTarget) event.currentTarget.close();
});

if (window.CAMPUSSETU_CURRENT_USER) {
  window.dispatchEvent(new CustomEvent("campussetu:auth-change", { detail: { user: window.CAMPUSSETU_CURRENT_USER } }));
}
