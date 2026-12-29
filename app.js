const seedReports = [
  {
    id: "CS-1048",
    title: "Water supply in Hostel Block B",
    description: "The second-floor washroom taps have been dry since yesterday morning.",
    category: "Hostel & living",
    location: "Hostel Block B",
    status: "In progress",
    date: "Today, 10:42 am",
    symbol: "≈",
  },
  {
    id: "CS-1031",
    title: "Library Wi-Fi in the east wing",
    description: "Connection drops repeatedly near the quiet study tables.",
    category: "Digital access",
    location: "Library",
    status: "Resolved",
    date: "Yesterday",
    symbol: "⌁",
  },
  {
    id: "CS-1017",
    title: "A light out near the south walkway",
    description: "The path between the student centre and dining hall is quite dark after sunset.",
    category: "Facilities",
    location: "Campus grounds",
    status: "Awaiting response",
    date: "12 Oct",
    symbol: "☼",
  },
];

const storageKey = "campussetu-demo-reports-v1";
const panels = [...document.querySelectorAll(".view-panel")];
const navLinks = [...document.querySelectorAll(".nav-link")];
const toast = document.querySelector("#toast");
const reportDialog = document.querySelector("#report-dialog");
const successDialog = document.querySelector("#success-dialog");
const reportForm = document.querySelector("#report-form");
let toastTimer;

function readLocalReports() {
  try {
    const stored = localStorage.getItem(storageKey);
    if (stored === null) return [];
    const parsed = JSON.parse(stored);
    return Array.isArray(parsed) ? parsed : [];
  } catch (error) {
    console.error("Could not read preview reports from this browser.", error);
    return [];
  }
}

let localReports = readLocalReports();
let activeView = "overview";

function allReports() {
  if (window.CAMPUSSETU_CURRENT_USER) {
    return window.CAMPUSSETU_CURRENT_USER.role === "STUDENT"
      ? window.CAMPUSSETU_GRIEVANCES || []
      : [];
  }
  return [...localReports, ...seedReports];
}

function setView(view) {
  const target = document.querySelector(`#view-${view}`);
  if (!target) return;
  activeView = view;
  panels.forEach((panel) => panel.classList.toggle("active", panel === target));
  navLinks.forEach((link) => link.classList.toggle("active", link.dataset.view === view));
  const activeLabel = navLinks.find((link) => link.dataset.view === view)?.querySelector("span:nth-child(2)")?.textContent;
  document.querySelector("#breadcrumb").textContent = activeLabel || "Overview";
  document.querySelector("#sidebar").classList.remove("open");
  if (view === "reports") renderReports(document.querySelector("#report-search").value);
  if (view === "campus") renderHostelMarkers();
  if (view === "warden") renderWardenQueue();
  window.dispatchEvent(new CustomEvent("campussetu:view-change", { detail: { view } }));
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function statusClass(status) {
  if (status === "Resolved") return "status-resolved";
  if (status === "In progress") return "status-progress";
  return "";
}

function reportRow(report, detailed = false) {
  const article = document.createElement("article");
  article.className = "report-row";
  article.tabIndex = 0;
  article.setAttribute("role", "button");
  article.setAttribute("aria-label", `${report.title}, ${report.status}`);
  const symbol = document.createElement("span");
  symbol.className = "report-symbol";
  symbol.textContent = report.symbol || "✳";
  const main = document.createElement("span");
  main.className = "report-main";
  const title = document.createElement("strong");
  title.textContent = report.title;
  const meta = document.createElement("small");
  meta.textContent = `${report.id} · ${report.location} · ${report.date}`;
  main.append(title, meta);
  if (detailed) {
    const description = document.createElement("span");
    description.className = "report-description";
    description.textContent = report.description;
    main.append(description);
  }
  const status = document.createElement("span");
  status.className = `status-pill ${statusClass(report.status)}`;
  status.textContent = report.status;
  article.append(symbol, main, status);
  if (detailed) {
    const arrow = document.createElement("span");
    arrow.className = "report-arrow";
    arrow.textContent = "↗";
    article.append(arrow);
  }
  const open = () => {
    if (report.caseId && typeof window.CAMPUSSETU_OPEN_GRIEVANCE === "function") {
      void window.CAMPUSSETU_OPEN_GRIEVANCE(report);
      return;
    }
    showToast("This is a preview record. Live timelines are not connected.");
  };
  article.addEventListener("click", open);
  article.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      open();
    }
  });
  return article;
}

function renderStudentTimeline(reports) {
  if (window.CAMPUSSETU_CURRENT_USER?.role !== "STUDENT") return;
  const timeline = document.querySelector("#timeline");
  document.querySelector("#timeline-label").textContent = "CASE STATUS";
  timeline.replaceChildren();
  if (reports.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "Status updates will appear here after you submit a grievance.";
    timeline.append(empty);
    return;
  }
  for (const report of reports.slice(0, 3)) {
    const item = document.createElement("div");
    item.className = "timeline-item";
    const marker = document.createElement("span");
    marker.className = "timeline-mark mark-coral";
    marker.textContent = report.status === "Closed" ? "✓" : "↗";
    const copy = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = `${report.status} · ${report.title}`;
    const meta = document.createElement("p");
    meta.textContent = `${report.id} · ${report.date}`;
    copy.append(title, meta);
    item.append(marker, copy);
    timeline.append(item);
  }
}

function renderReports(search = "") {
  const reports = allReports();
  const recent = document.querySelector("#recent-reports");
  const full = document.querySelector("#all-reports");
  recent.replaceChildren(...reports.slice(0, 3).map((report) => reportRow(report)));
  const normalizedSearch = search.trim().toLocaleLowerCase();
  const filtered = reports.filter((report) =>
    `${report.title} ${report.description} ${report.location} ${report.category} ${report.id}`.toLocaleLowerCase().includes(normalizedSearch),
  );
  full.replaceChildren(...filtered.map((report) => reportRow(report, true)));
  if (filtered.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = window.CAMPUSSETU_CURRENT_USER?.role === "STUDENT"
      ? "No campus grievances have been submitted from this account yet."
      : "No reports match that search. Try a different word.";
    full.append(empty);
  }
  const reportLabel = document.querySelector("#report-data-label");
  if (reportLabel) {
    reportLabel.textContent = window.CAMPUSSETU_CURRENT_USER?.role === "STUDENT"
      ? "CAMPUS SUBMISSIONS"
      : "DEMO + LOCAL REPORTS";
  }
  document.querySelector("#report-count").textContent = String(reports.length).padStart(2, "0");
  document.querySelector("#stat-total").textContent = String(reports.length).padStart(2, "0");
  const statusKey = (item) => String(item.status).toLocaleUpperCase().replaceAll(" ", "_");
  const pendingCount = reports.filter((item) => ["AWAITING_RESPONSE", "SUBMITTED", "INITIAL_REVIEW"].includes(statusKey(item))).length;
  const progressCount = reports.filter((item) => ["IN_PROGRESS", "ASSIGNED", "UNDER_INVESTIGATION", "ACTION_TAKEN", "RESOLUTION_PROPOSED", "REOPENED", "APPEALED"].includes(statusKey(item))).length;
  const resolvedCount = reports.filter((item) => ["RESOLVED", "CLOSED"].includes(statusKey(item))).length;
  document.querySelector("#stat-pending").textContent = String(pendingCount).padStart(2, "0");
  document.querySelector("#stat-progress").textContent = String(progressCount).padStart(2, "0");
  document.querySelector("#stat-resolved").textContent = String(resolvedCount).padStart(2, "0");
  document.querySelector("#report-account-label").textContent = window.CAMPUSSETU_CURRENT_USER?.role === "STUDENT"
    ? "Connected case records"
    : "Across this demo account";
  renderStudentTimeline(reports);
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("show");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove("show"), 3000);
}

function openReportForm() {
  if (window.CAMPUSSETU_CURRENT_USER && window.CAMPUSSETU_CURRENT_USER.role !== "STUDENT") {
    showToast("Grievances can be submitted from a student account.");
    return;
  }
  document.querySelector("#form-error").textContent = "";
  if (!reportDialog.open) reportDialog.showModal();
  document.querySelector("#report-title").focus();
}

function classifyText(text) {
  const value = text.toLocaleLowerCase();
  const checks = [
    { words: ["hostel", "water", "tap", "room", "warden", "washroom", "mess"], category: "Hostel & living", department: "Hostel support" },
    { words: ["wifi", "wi-fi", "internet", "login", "portal", "computer"], category: "Digital access", department: "IT support" },
    { words: ["class", "exam", "teacher", "lecture", "grade", "course"], category: "Learning & academics", department: "Academic office" },
    { words: ["dark", "light", "broken", "leak", "bench", "building", "clean"], category: "Facilities", department: "Campus facilities" },
    { words: ["bus", "transport", "walkway", "road", "shuttle"], category: "Getting around", department: "Campus transport" },
    { words: ["unsafe", "threat", "harass", "follow", "danger"], category: "Safety concern", department: "A trained human reviewer" },
  ];
  return checks.find((check) => check.words.some((word) => value.includes(word)));
}

function updateSuggestion() {
  const text = `${document.querySelector("#report-title").value} ${document.querySelector("#report-description").value}`.trim();
  const match = classifyText(text);
  const suggestion = document.querySelector("#suggestion-text");
  const categorySelect = document.querySelector("#report-category");
  if (!match) {
    suggestion.textContent = "Share a few details and we'll offer a simple, on-device suggestion.";
    return;
  }
  suggestion.textContent = `This sounds closest to ${match.category}. A real system could route it to ${match.department}; please have a person review it.`;
  if (categorySelect.value === "Not sure yet") categorySelect.value = match.category;
}

function createReport(formData) {
  const title = String(formData.get("title") || "").trim();
  const description = String(formData.get("description") || "").trim();
  if (title.length < 4 || description.length < 10) {
    throw new Error("Please add a title (at least 4 characters) and a little more detail (at least 10 characters).");
  }
  const report = {
    id: `LOCAL-${Date.now().toString().slice(-6)}`,
    title,
    description,
    category: String(formData.get("category") || "Not sure yet"),
    location: String(formData.get("location") || "Choose a place"),
    status: "Awaiting response",
    date: "Just now · saved here",
    privacy: String(formData.get("privacy") || "Confidential"),
    attachmentName: document.querySelector("#report-evidence").files[0]?.name || "",
    symbol: "✳",
    createdAt: new Date().toISOString(),
  };
  const next = [report, ...localReports];
  try {
    localStorage.setItem(storageKey, JSON.stringify(next));
  } catch (error) {
    console.error("Could not save preview report in this browser.", error);
    throw new Error("This browser could not save the report. Check local storage settings and try again.");
  }
  localReports = next;
  return report;
}

document.querySelectorAll("[data-view]").forEach((button) => {
  button.addEventListener("click", () => setView(button.dataset.view));
});
document.querySelectorAll("[data-open-report]").forEach((button) => button.addEventListener("click", openReportForm));
document.querySelector("#menu-toggle").addEventListener("click", () => document.querySelector("#sidebar").classList.toggle("open"));
document.querySelector("#menu-close").addEventListener("click", () => document.querySelector("#sidebar").classList.remove("open"));
document.querySelector(".notice-dismiss").addEventListener("click", (event) => event.currentTarget.closest(".preview-notice").remove());
document.querySelector("#notification-toggle").addEventListener("click", () => {
  const popover = document.querySelector("#notification-popover");
  popover.hidden = !popover.hidden;
});
document.addEventListener("click", (event) => {
  if (!event.target.closest("#notification-toggle") && !event.target.closest("#notification-popover")) {
    document.querySelector("#notification-popover").hidden = true;
  }
});
document.querySelector("#report-search").addEventListener("input", (event) => renderReports(event.currentTarget.value));
document.querySelector("#report-title").addEventListener("input", updateSuggestion);
document.querySelector("#report-description").addEventListener("input", updateSuggestion);
document.querySelector("#report-evidence").addEventListener("change", (event) => {
  document.querySelector("#file-name").textContent = event.currentTarget.files[0]?.name || "";
});
document.querySelector("#dialog-close").addEventListener("click", () => reportDialog.close());
document.querySelector("#cancel-report").addEventListener("click", () => reportDialog.close());
document.querySelector("#success-done").addEventListener("click", () => successDialog.close());
reportDialog.addEventListener("click", (event) => {
  if (event.target === reportDialog) reportDialog.close();
});
successDialog.addEventListener("click", (event) => {
  if (event.target === successDialog) successDialog.close();
});
reportForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const errorNode = document.querySelector("#form-error");
  const submitButton = reportForm.querySelector('button[type="submit"]');
  errorNode.textContent = "";
  submitButton.disabled = true;
  try {
    const formData = new FormData(reportForm);
    const report = window.CAMPUSSETU_CURRENT_USER?.role === "STUDENT"
      ? await window.CAMPUSSETU_SUBMIT_GRIEVANCE(formData)
      : createReport(formData);
    reportForm.reset();
    document.querySelector("#file-name").textContent = "";
    updateSuggestion();
    reportDialog.close();
    const isLiveSubmission = Boolean(report.caseId);
    document.querySelector("#success-eyebrow").textContent = isLiveSubmission
      ? "RECEIVED BY THE CAMPUS SERVICE"
      : "SAVED ON THIS DEVICE ONLY";
    document.querySelector("#success-copy").textContent = isLiveSubmission
      ? `${report.id} was submitted. You can follow status updates under My reports.`
      : `${report.id} is saved in this browser. You can find it under My reports.`;
    document.querySelector("#success-reminder").textContent = isLiveSubmission
      ? "Keep your reference ID. Your account is linked for private tracking; anonymity limits are explained in the reporting form."
      : "This is a preview, not a real submission. No campus team can see this report.";
    successDialog.showModal();
    renderReports();
    if (typeof renderWardenQueue === "function") renderWardenQueue();
    if (typeof renderHostelMarkers === "function") renderHostelMarkers();
    setView("reports");
  } catch (error) {
    errorNode.textContent = error instanceof Error ? error.message : "The report could not be saved.";
  } finally {
    submitButton.disabled = false;
  }
});

window.CAMPUSSETU_RENDER_REPORTS = renderReports;
renderReports();
setView(activeView);

const hostelWorkflowKey = "campussetu-hostel-status-updates-v1";
let selectedWardenReportId = null;
let selectedBuilding = null;

function readStatusUpdates() {
  try {
    const parsed = JSON.parse(localStorage.getItem(hostelWorkflowKey) || "{}");
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

let statusUpdates = readStatusUpdates();

function effectiveStatus(report) {
  return statusUpdates[report.id] || report.status;
}

function hostelReports() {
  return allReports().filter((report) =>
    report.location === "Hostel Block B" ||
    report.location === "Hostel Block A" ||
    report.category === "Hostel & living",
  );
}

function renderHostelMarkers() {
  const hostelCount = hostelReports().filter((report) => effectiveStatus(report) !== "Resolved").length;
  const hotspot = document.querySelector("#hostel-hotspot");
  hotspot.hidden = hostelCount === 0;
  hotspot.textContent = String(hostelCount);
  document.querySelector("#building-issue-count").textContent = String(hostelCount);
}

function selectBuilding(button) {
  selectedBuilding = button.dataset.building;
  document.querySelectorAll(".campus-building").forEach((building) => building.classList.toggle("selected", building === button));
  const detailName = document.querySelector("#building-name");
  const detailCopy = document.querySelector("#building-copy");
  const serviceButton = document.querySelector("#building-service-button");
  detailName.textContent = selectedBuilding;

  const descriptions = {
    Library: "Illustrative LibraryConnect location. Browse the map in this demo; no catalogue or occupancy data is connected.",
    "Academic Block": "Illustrative AcademicTrust location. No verified academic records or live room data are connected.",
    "Hostel Block B": "HostelCare 360 is represented here. Submit a hostel complaint or review its status in the Warden desk.",
    "Dining Hall": "Illustrative CanteenQuality location. No menu, vendor, inspection, or live sensor data is connected.",
    "Student Centre": "Illustrative student services location. No real office routing or appointment data is connected.",
    "Sports Ground": "Illustrative campus sports location. No booking or live event data is connected.",
  };
  detailCopy.textContent = descriptions[selectedBuilding];
  serviceButton.hidden = selectedBuilding !== "Hostel Block B";
  renderHostelMarkers();
}

document.querySelectorAll("[data-building]").forEach((button) => {
  button.addEventListener("click", () => selectBuilding(button));
});

document.querySelector("#building-service-button").addEventListener("click", () => {
  openReportForm();
  const location = document.querySelector("#report-location");
  const category = document.querySelector("#report-category");
  location.value = "Hostel Block B";
  category.value = "Hostel & living";
  updateSuggestion();
});

document.querySelectorAll("[data-twin-view]").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelectorAll("[data-twin-view]").forEach((item) => item.classList.toggle("active", item === button));
    document.querySelector("#campus-world").dataset.view = button.dataset.twinView;
  });
});

document.querySelector("#building-search").addEventListener("input", (event) => {
  const search = event.target.value.trim().toLowerCase();
  document.querySelectorAll("[data-building]").forEach((button) => {
    button.hidden = Boolean(search) && !button.dataset.building.toLowerCase().includes(search);
  });
});

function renderWardenQueue() {
  const reports = hostelReports();
  const list = document.querySelector("#warden-report-list");
  list.replaceChildren();
  document.querySelector("#warden-queue-count").textContent = `${reports.filter((report) => effectiveStatus(report) !== "Resolved").length} open`;

  reports.forEach((report) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `warden-row${selectedWardenReportId === report.id ? " selected" : ""}`;
    const main = document.createElement("span");
    const title = document.createElement("strong");
    title.textContent = report.title;
    const meta = document.createElement("small");
    meta.textContent = `${report.id} · ${report.location} · ${effectiveStatus(report)}`;
    main.append(title, meta);
    const status = document.createElement("span");
    status.className = `status-pill ${statusClass(effectiveStatus(report))}`;
    status.textContent = effectiveStatus(report);
    button.append(main, status);
    button.addEventListener("click", () => selectWardenReport(report.id));
    list.append(button);
  });

  if (!reports.length) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "No HostelCare reports are in this local demo.";
    list.append(empty);
  }
}

function selectWardenReport(reportId) {
  const report = hostelReports().find((item) => item.id === reportId);
  if (!report) return;
  selectedWardenReportId = reportId;
  document.querySelector("#warden-detail-title").textContent = report.title;
  document.querySelector("#warden-detail-copy").textContent = report.description;
  const statusSelect = document.querySelector("#warden-status");
  statusSelect.disabled = false;
  statusSelect.value = effectiveStatus(report);
  document.querySelector("#warden-update").disabled = false;
  renderWardenQueue();
}

document.querySelector("#warden-update").addEventListener("click", () => {
  if (!selectedWardenReportId) return;
  const nextStatus = document.querySelector("#warden-status").value;
  statusUpdates = { ...statusUpdates, [selectedWardenReportId]: nextStatus };
  localStorage.setItem(hostelWorkflowKey, JSON.stringify(statusUpdates));
  renderReports();
  renderWardenQueue();
  renderHostelMarkers();
  const report = allReports().find((item) => item.id === selectedWardenReportId);
  if (report) {
    report.status = nextStatus;
  }
  document.querySelector("#notification-popover").innerHTML =
    `<strong>HostelCare update</strong><p>${selectedWardenReportId} is now ${nextStatus}.</p><span>LOCAL DEMO · NO SERVER NOTIFICATION</span>`;
  showToast(`Status updated: ${nextStatus}`);
});

renderHostelMarkers();
renderWardenQueue();
