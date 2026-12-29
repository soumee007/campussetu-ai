const signals = [
  {
    id: "CTI-DEMO-01",
    title: "Scholarship link reported",
    type: "Lookalike-domain indicator",
    source: "Synthetic student report · generated for this demo",
    confidence: "Low · indicator only",
    severity: "High",
    status: "Unverified claim",
    indicator: "scholarship-campus.example",
    related: "ScholarTrack · PhishingGuard",
    collected: "Synthetic timeline · not collected",
    summary: "A fictional report describes a scholarship link that resembles an official service. No URL lookup or domain scan was performed.",
  },
  {
    id: "CTI-DEMO-02",
    title: "Credential exposure notification",
    type: "Provider notification sample",
    source: "Synthetic vetted-provider alert · fictional",
    confidence: "Provider signal · unverified",
    severity: "High",
    status: "Provider alert",
    indicator: "[redacted]@example.invalid",
    related: "IdentityGuard · PhishingGuard",
    collected: "Synthetic timeline · not collected",
    summary: "A fictional provider-style alert is shown to demonstrate provenance tracking. No email address or password was checked or exposed.",
  },
  {
    id: "CTI-DEMO-03",
    title: "Internship fee request",
    type: "Recruitment report",
    source: "Synthetic CareerGuard report · generated for this demo",
    confidence: "Low · awaiting human review",
    severity: "Medium",
    status: "Needs review",
    indicator: "internships-campus.example",
    related: "CareerGuard · PhishingGuard",
    collected: "Synthetic timeline · not collected",
    summary: "A fictional student report mentions an upfront fee. A fee request is a review indicator, not proof of fraud.",
  },
  {
    id: "CTI-DEMO-04",
    title: "Database exposure claim",
    type: "Provider mention summary",
    source: "Synthetic provider summary · no illicit content",
    confidence: "Unverified claim",
    severity: "Medium",
    status: "Unverified claim",
    indicator: "Institution name · placeholder",
    related: "IdentityGuard · CampusPulse",
    collected: "Synthetic timeline · not collected",
    summary: "This fictional summary contains no copied post, leaked record, or personal information. An underground claim would remain unverified until authorized investigation.",
  },
  {
    id: "CTI-DEMO-05",
    title: "Portal component advisory sample",
    type: "Public-advisory placeholder",
    source: "Synthetic public advisory reference · fictional",
    confidence: "Low · affected version unknown",
    severity: "Low",
    status: "Needs review",
    indicator: "DEMO-2026-001 · not a real advisory",
    related: "IdentityGuard · InfraMind",
    collected: "Synthetic timeline · not collected",
    summary: "A fictional advisory placeholder demonstrates how an analyst might record affected-product verification without asserting a campus vulnerability.",
  },
  {
    id: "CTI-DEMO-06",
    title: "Notice sender mismatch",
    type: "Email-sender indicator",
    source: "Synthetic PhishingGuard report · generated for this demo",
    confidence: "Low · sender not validated",
    severity: "Low",
    status: "Under investigation",
    indicator: "campus-notice.example",
    related: "PhishingGuard · DigitalNotice Trust",
    collected: "Synthetic timeline · not collected",
    summary: "A fictional report describes a sender-domain mismatch. No email was fetched and no sender identity was verified.",
    assignee: "IT security team · demo",
  },
];

const auditEntries = [];
const searchInput = document.querySelector("#threat-search");
const severityFilter = document.querySelector("#threat-severity-filter");
const signalList = document.querySelector("#threat-signal-list");
let selectedSignalId = signals[0].id;

function addText(parent, tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.textContent = text;
  parent.append(element);
  return element;
}

function statusClass(status) {
  if (status === "Under investigation") return "is-investigating";
  if (status === "Provider alert") return "is-provider";
  if (status === "Needs review") return "is-review";
  return "is-unverified";
}

function renderCounts() {
  document.querySelector("#threat-count-total").textContent = String(signals.length).padStart(2, "0");
  document.querySelector("#threat-count-review").textContent = String(
    signals.filter((signal) => signal.status !== "Under investigation").length,
  ).padStart(2, "0");
  document.querySelector("#threat-count-investigating").textContent = String(
    signals.filter((signal) => signal.status === "Under investigation").length,
  ).padStart(2, "0");

  const severityContainer = document.querySelector("#threat-severity-bars");
  severityContainer.replaceChildren();
  ["High", "Medium", "Low"].forEach((severity) => {
    const count = signals.filter((signal) => signal.severity === severity).length;
    const row = document.createElement("div");
    row.className = `threat-severity-row severity-${severity.toLowerCase()}`;
    addText(row, "span", "", severity);
    const track = document.createElement("span");
    track.className = "threat-severity-track";
    const fill = document.createElement("i");
    fill.style.setProperty("--severity-width", `${(count / signals.length) * 100}%`);
    track.append(fill);
    row.append(track);
    addText(row, "strong", "", String(count).padStart(2, "0"));
    severityContainer.append(row);
  });
}

function renderRecent() {
  const container = document.querySelector("#threat-recent-list");
  container.replaceChildren();
  signals.slice(0, 4).forEach((signal) => {
    const item = document.createElement("article");
    item.className = "threat-recent-item";
    addText(item, "span", `threat-feed-dot ${statusClass(signal.status)}`, "");
    const copy = document.createElement("div");
    addText(copy, "strong", "", signal.title);
    addText(copy, "small", "", `${signal.id} · ${signal.status}`);
    item.append(copy);
    container.append(item);
  });
}

function renderSignals() {
  const query = searchInput.value.trim().toLocaleLowerCase();
  const severity = severityFilter.value;
  const filtered = signals.filter((signal) => {
    const matchesQuery = `${signal.id} ${signal.title} ${signal.type} ${signal.indicator} ${signal.related}`
      .toLocaleLowerCase().includes(query);
    return matchesQuery && (severity === "all" || signal.severity === severity);
  });
  signalList.replaceChildren();

  if (filtered.length === 0) {
    addText(signalList, "p", "threat-empty-state", "No sample signals match these filters.");
    return;
  }

  filtered.forEach((signal) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `threat-signal ${signal.id === selectedSignalId ? "selected" : ""}`;
    button.setAttribute("aria-pressed", String(signal.id === selectedSignalId));
    button.addEventListener("click", () => {
      selectedSignalId = signal.id;
      renderSignals();
      renderDetails();
    });
    const rowTop = document.createElement("span");
    rowTop.className = "threat-signal-top";
    addText(rowTop, "strong", "", signal.title);
    addText(rowTop, "span", `threat-priority priority-${signal.severity.toLowerCase()}`, signal.severity);
    button.append(rowTop);
    addText(button, "span", "threat-signal-meta", `${signal.id} · ${signal.type}`);
    const rowBottom = document.createElement("span");
    rowBottom.className = "threat-signal-bottom";
    addText(rowBottom, "span", `threat-status ${statusClass(signal.status)}`, signal.status);
    addText(rowBottom, "span", "", signal.confidence);
    button.append(rowBottom);
    signalList.append(button);
  });
}

function renderDetails() {
  const signal = signals.find((item) => item.id === selectedSignalId);
  if (!signal) return;
  document.querySelector("#threat-detail-id").textContent = signal.id;
  document.querySelector("#threat-detail-title").textContent = signal.title;
  document.querySelector("#threat-detail-status").textContent = signal.status;
  document.querySelector("#threat-detail-status").className = `threat-status ${statusClass(signal.status)}`;
  document.querySelector("#threat-detail-summary").textContent = signal.summary;
  document.querySelector("#threat-detail-type").textContent = signal.type;
  document.querySelector("#threat-detail-source").textContent = signal.source;
  document.querySelector("#threat-detail-confidence").textContent = signal.confidence;
  document.querySelector("#threat-detail-time").textContent = signal.collected;
  document.querySelector("#threat-detail-indicator").textContent = signal.indicator;
  document.querySelector("#threat-detail-related").textContent = signal.related;
  document.querySelector("#threat-assignee").value = signal.assignee || "Demo analyst";
  document.querySelector("#threat-start-review").disabled = signal.status === "Under investigation";
  document.querySelector("#threat-start-review").textContent = signal.status === "Under investigation"
    ? "Review in progress · demo"
    : "Start review";
  document.querySelector("#threat-note").value = signal.note || "";
  document.querySelector("#threat-note-message").textContent = "";
}

function renderAudit() {
  const container = document.querySelector("#threat-audit-list");
  container.replaceChildren();
  if (auditEntries.length === 0) {
    addText(container, "p", "threat-empty-state", "No actions yet. Demo actions are temporary and are not saved as an audit record.");
    return;
  }
  auditEntries.forEach((entry) => {
    const row = document.createElement("div");
    row.className = "threat-audit-row";
    addText(row, "time", "", entry.time);
    addText(row, "strong", "", entry.action);
    addText(row, "span", "", `${entry.signalId} · ${entry.actor}`);
    container.append(row);
  });
}

function addDemoEvent(action, signal) {
  auditEntries.unshift({
    action,
    signalId: signal.id,
    actor: "Demo analyst",
    time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
  });
  renderAudit();
}

function updateFilters() {
  renderSignals();
  renderDetails();
}

searchInput.addEventListener("input", updateFilters);
severityFilter.addEventListener("change", updateFilters);

document.querySelector("#threat-start-review").addEventListener("click", () => {
  const signal = signals.find((item) => item.id === selectedSignalId);
  if (!signal || signal.status === "Under investigation") return;
  signal.status = "Under investigation";
  signal.assignee = signal.assignee || "Demo analyst";
  addDemoEvent("Started demo review", signal);
  renderCounts();
  renderRecent();
  renderSignals();
  renderDetails();
});

document.querySelector("#threat-assign-button").addEventListener("click", () => {
  const signal = signals.find((item) => item.id === selectedSignalId);
  if (!signal) return;
  signal.assignee = document.querySelector("#threat-assignee").value;
  addDemoEvent(`Assigned to ${signal.assignee}`, signal);
  document.querySelector("#threat-note-message").textContent = "Assignment changed for this page session only.";
});

document.querySelector("#threat-note-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const signal = signals.find((item) => item.id === selectedSignalId);
  const note = document.querySelector("#threat-note").value.trim();
  if (!signal || !note) {
    document.querySelector("#threat-note-message").textContent = "Enter a non-sensitive demo note first.";
    return;
  }
  signal.note = note;
  addDemoEvent("Saved a temporary demo note", signal);
  document.querySelector("#threat-note-message").textContent = "Note held in memory for this page only; it will be cleared when you leave.";
});

renderCounts();
renderRecent();
renderSignals();
renderDetails();
renderAudit();
