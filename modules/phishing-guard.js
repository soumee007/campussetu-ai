import { getFirebaseClient, isFirebaseConfigured } from "../services/firebase.js";

const apiBaseUrl = (window.CAMPUSSETU_API_BASE_URL || "").replace(/\/+$/, "");
const localReportKey = "campussetu-phishing-demo-reports-v1";
const analysisForm = document.querySelector("#phishing-analysis-form");
const reportForm = document.querySelector("#phishing-report-form");
const contentType = document.querySelector("#phishing-content-type");
const contentInput = document.querySelector("#phishing-content");
const analysisStatus = document.querySelector("#phishing-form-status");
const reportStatus = document.querySelector("#phishing-report-status");
const findingsNode = document.querySelector("#phishing-findings");
const reportsNode = document.querySelector("#phishing-reports-list");
const engineStatus = document.querySelector("#phishing-engine-status");

function localAnalysis(type, content) {
  const findings = [];
  const lower = content.toLowerCase();
  if (type === "URL") {
    let parsed;
    const explicitScheme = content.match(/^([a-z][a-z\d+.-]*):/i);
    if (explicitScheme && !["http", "https"].includes(explicitScheme[1].toLowerCase())) {
      findings.push({
        code: "URL_UNSUPPORTED_SCHEME",
        title: "Unsupported link scheme",
        explanation: "This is not a standard web address. Do not open it; verify the sender through a trusted channel.",
      });
    } else {
      try {
        parsed = new URL(/^https?:\/\//i.test(content) ? content : `https://${content}`);
      } catch {
        findings.push({
          code: "URL_PARSE_ERROR",
          title: "URL could not be parsed",
          explanation: "The text is not in a URL form this local parser recognizes.",
        });
      }
    }
    if (parsed) {
      if (parsed.username || parsed.password) {
        findings.push({
          code: "URL_EMBEDDED_CREDENTIALS",
          title: "Credentials appear inside the URL",
          explanation: "URLs containing text before the hostname can disguise the destination. Do not open it.",
        });
      }
      if (/^(xn--)|\.xn--/i.test(parsed.hostname)) {
        findings.push({
          code: "URL_IDN_HOST",
          title: "Internationalized hostname",
          explanation: "This hostname uses encoded international characters; inspect the spelling carefully.",
        });
      }
      if (parsed.protocol !== "https:") {
        findings.push({
          code: "URL_NOT_HTTPS",
          title: "Connection is not HTTPS",
          explanation: "The URL does not specify HTTPS. This alone does not determine whether a site is malicious.",
        });
      }
      if (parsed.hostname.split(".").length > 4) {
        findings.push({
          code: "URL_MANY_SUBDOMAINS",
          title: "Many hostname labels",
          explanation: "The hostname has several subdomain labels. Check the registered domain rather than visible brand words.",
        });
      }
    }
  } else {
    if (["urgent", "immediately", "suspended", "verify now", "act now", "expires today"].some((word) => lower.includes(word))) {
      findings.push({
        code: "MESSAGE_URGENCY",
        title: "Urgency language",
        explanation: "Urgent language can pressure people into acting before checking a request.",
      });
    }
    if (["password", "passcode", "one-time code", "verification code", "otp"].some((word) => lower.includes(word))) {
      findings.push({
        code: "MESSAGE_SECRET_REQUEST",
        title: "Message mentions authentication secrets",
        explanation: "Never share passwords, one-time codes, or recovery codes in response to a message.",
      });
    }
    if (/https?:\/\/[^\s<>()"']+/i.test(content)) {
      findings.push({
        code: "MESSAGE_CONTAINS_LINK",
        title: "Message contains a link",
        explanation: "Do not open a suspicious link. Check its address through a trusted channel instead.",
      });
    }
  }
  return {
    contentType: type,
    findings,
    assessment: findings.length ? "REVIEW_RECOMMENDED" : "NO_OBVIOUS_INDICATORS",
    source: "Local rule-based inspection",
    externalLookup: false,
    humanReviewRequired: true,
  };
}

function appendFinding(finding) {
  const card = document.createElement("article");
  card.className = "phishing-finding";
  const title = document.createElement("strong");
  title.textContent = finding.title;
  const explanation = document.createElement("p");
  explanation.textContent = finding.explanation;
  card.append(title, explanation);
  findingsNode.append(card);
}

function renderAnalysis(result, fallback = false) {
  document.querySelector("#phishing-result-title").textContent =
    result.assessment === "REVIEW_RECOMMENDED" ? "Review recommended" : "No obvious indicators found";
  document.querySelector("#phishing-result-summary").textContent =
    result.assessment === "REVIEW_RECOMMENDED"
      ? "These text-based indicators are not proof of phishing. Confirm through an independent, trusted channel."
      : "The local checks did not find these common indicators. That does not prove the content is safe.";
  findingsNode.replaceChildren();
  if (result.findings.length) {
    result.findings.forEach(appendFinding);
  } else {
    const empty = document.createElement("p");
    empty.className = "phishing-empty";
    empty.textContent = "No matching rule was triggered. Use caution and verify unexpected requests independently.";
    findingsNode.append(empty);
  }
  document.querySelector("#phishing-source").textContent =
    `${result.source}. External lookup: ${result.externalLookup ? "performed" : "not performed"}. Human review required.`;
  analysisStatus.textContent = fallback
    ? "The API could not be reached. A local rule-based check was used instead."
    : "Analysis complete. No URL was opened.";
}

async function analyze(type, content) {
  const response = await fetch(`${apiBaseUrl}/api/v1/phishing/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ contentType: type, content }),
  });
  if (!response.ok) {
    throw new Error(`Analysis service returned ${response.status}.`);
  }
  return response.json();
}

function readLocalReports() {
  try {
    const data = JSON.parse(localStorage.getItem(localReportKey) || "[]");
    return Array.isArray(data) ? data : [];
  } catch (error) {
    console.error("Could not load local PhishingGuard reports.", error);
    return [];
  }
}

function renderReports(reports, local = false) {
  reportsNode.replaceChildren();
  if (!reports.length) {
    const empty = document.createElement("p");
    empty.className = "phishing-empty";
    empty.textContent = "No submitted reports yet.";
    reportsNode.append(empty);
    return;
  }
  reports.slice(0, 10).forEach((report) => {
    const row = document.createElement("div");
    row.className = "phishing-report-row";
    const copy = document.createElement("span");
    const summary = document.createElement("strong");
    summary.textContent = report.summary;
    const reference = document.createElement("small");
    reference.textContent = `${report.id} · ${report.status}`;
    copy.append(summary, reference);
    const badge = document.createElement("span");
    badge.className = "phishing-report-badge";
    badge.textContent = local ? "LOCAL ONLY" : report.status;
    row.append(copy, badge);
    reportsNode.append(row);
  });
}

function redactSensitiveValues(content) {
  return content.replace(
    /\b(password|passcode|otp|one[- ]time code)\b(\s*[:=]\s*)\S+/gi,
    "$1$2[REDACTED]",
  );
}

async function firebaseToken() {
  if (!isFirebaseConfigured()) return null;
  const { auth } = await getFirebaseClient();
  if (!auth.currentUser) {
    throw new Error("Sign in with a verified Firebase student account to submit a report to the campus service.");
  }
  return auth.currentUser.getIdToken();
}

async function loadReports() {
  if (!isFirebaseConfigured()) {
    renderReports(readLocalReports(), true);
    reportStatus.textContent = "Preview mode: reports are stored only in this browser.";
    return;
  }
  try {
    const token = await firebaseToken();
    const response = await fetch(`${apiBaseUrl}/api/v1/phishing/reports`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response.ok) throw new Error(`Report service returned ${response.status}.`);
    renderReports(await response.json());
    reportStatus.textContent = "Reports loaded from the authenticated campus service.";
  } catch (error) {
    renderReports([]);
    reportStatus.textContent = error instanceof Error ? error.message : "Could not load your reports.";
  }
}

analysisForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const content = redactSensitiveValues(contentInput.value.trim());
  if (!content) return;
  const type = contentType.value;
  analysisStatus.textContent = "Checking text locally and with the configured rule service…";
  engineStatus.textContent = "Checking rule service";
  const analyzeButton = analysisForm.querySelector("button[type='submit']");
  analyzeButton.disabled = true;
  try {
    try {
      renderAnalysis(await analyze(type, content));
      engineStatus.textContent = "Rule service available · no reputation feed";
    } catch {
      renderAnalysis(localAnalysis(type, content), true);
      engineStatus.textContent = "Local rules · API unavailable";
    }
  } finally {
    analyzeButton.disabled = false;
  }
});

document.querySelector("#phishing-eml").addEventListener("change", async (event) => {
  const file = event.currentTarget.files?.[0];
  if (!file) return;
  if (file.size > 256000) {
    analysisStatus.textContent = "The .eml file is larger than 256 KB. Choose a smaller file.";
    event.currentTarget.value = "";
    return;
  }
  try {
    contentType.value = "MESSAGE";
    contentInput.value = await file.text();
    document.querySelector("#phishing-file-label").textContent = `${file.name} read locally. The file itself was not uploaded.`;
  } catch (error) {
    analysisStatus.textContent = error instanceof Error ? `Could not read the .eml file: ${error.message}` : "Could not read the .eml file.";
  }
});

reportForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submitButton = reportForm.querySelector("button[type='submit']");
  const summary = document.querySelector("#phishing-report-summary").value.trim();
  const content = redactSensitiveValues(contentInput.value.trim());
  if (!content) {
    reportStatus.textContent = "Paste the suspicious URL or message before submitting a report.";
    return;
  }
  submitButton.disabled = true;
  reportStatus.textContent = "Submitting report…";
  try {
    if (!isFirebaseConfigured()) {
      const reports = readLocalReports();
      const now = new Date().toISOString();
      const report = {
        id: `LOCAL-${Date.now().toString().slice(-6)}`,
        summary,
        contentType: contentType.value,
        content,
        status: "RECEIVED",
        createdAt: now,
        updatedAt: now,
      };
      localStorage.setItem(localReportKey, JSON.stringify([report, ...reports]));
      renderReports([report, ...reports], true);
      reportStatus.textContent = "Saved in this browser only. Campus staff cannot see this local preview report.";
    } else {
      const token = await firebaseToken();
      const response = await fetch(`${apiBaseUrl}/api/v1/phishing/reports`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          summary,
          contentType: contentType.value,
          content,
        }),
      });
      if (!response.ok) {
        const detail = await response.json().catch(() => ({}));
        throw new Error(detail.detail || `The report service returned ${response.status}.`);
      }
      const report = await response.json();
      reportStatus.textContent = `Report ${report.id} was accepted by the configured campus service.`;
      await loadReports();
    }
    reportForm.reset();
  } catch (error) {
    reportStatus.textContent = error instanceof Error ? error.message : "The report could not be submitted.";
  } finally {
    submitButton.disabled = false;
  }
});

engineStatus.textContent = apiBaseUrl ? "Local rules available" : "Browser fallback available";
loadReports();
