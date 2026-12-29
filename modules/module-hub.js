const modules = window.CAMPUSSETU_MODULES || [];
const moduleGrid = document.querySelector("#module-grid");
const futureGrid = document.querySelector("#module-future-grid");
const moduleDialog = document.querySelector("#module-dialog");
const twinPreview = document.querySelector("#module-twin-preview");
const workspaceViews = {
  identityguard: "identityguard",
  evidencevault: "evidencevault",
  safecampus: "safecampus",
  careerguard: "careerguard",
};

const twinBuildingDescriptions = {
  "Hostel Block B": "Illustrative maintenance marker only. No room-level records or location telemetry are connected.",
  Library: "Illustrative building marker only. No catalogue, occupancy, or sensor data is connected.",
  "Academic Block": "Illustrative building marker only. No academic cases or verified campus coordinates are shown.",
  "Student Centre": "Illustrative building marker only. No live service or incident data is connected.",
};

function addText(parent, tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.textContent = text;
  parent.append(element);
  return element;
}

function renderModule(module) {
  const card = document.createElement("article");
  card.className = "module-card";
  const top = document.createElement("div");
  top.className = "module-card-top";
  addText(top, "span", "module-icon", module.icon);
  addText(top, "span", "module-group", module.group);
  card.append(top);
  addText(card, "h3", "", module.name);
  addText(card, "p", "module-summary", module.summary);
  const moduleState = module.slug === "phishingguard" || workspaceViews[module.slug]
    ? "Authenticated workflow"
    : module.slug === "digital-twin"
      ? "Interactive campus preview"
      : module.slug === "hostelcare"
        ? "Local workflow preview"
        : module.group === "Future concepts"
          ? "Concept preview"
          : "Service outline";
  addText(card, "span", "module-contract", moduleState);
  const button = addText(
    card,
    "button",
    "module-open",
    module.slug === "digital-twin"
      ? "Open campus preview ↗"
      : module.slug === "phishingguard"
        ? "Open PhishingGuard ↗"
        : workspaceViews[module.slug]
          ? `Open ${module.name} ↗`
          : "Review module outline ↗",
  );
  button.type = "button";
  button.addEventListener("click", () => {
    if (module.slug === "digital-twin") {
      const campusNav = document.querySelector(".side-nav [data-view='campus']");
      if (campusNav) campusNav.click();
      return;
    }
    if (module.slug === "phishingguard") {
      const phishingNav = document.querySelector(".side-nav [data-view='phishing']");
      if (phishingNav) phishingNav.click();
      return;
    }
    if (workspaceViews[module.slug]) {
      const workspaceNav = document.querySelector(`.side-nav [data-view='${workspaceViews[module.slug]}']`);
      if (workspaceNav) workspaceNav.click();
      return;
    }
    openModule(module);
  });
  return card;
}

function openModule(module) {
  document.querySelector("#module-dialog-title").textContent = module.name;
  document.querySelector("#module-dialog-summary").textContent = module.summary;
  const populateList = (selector, entries, emptyMessage) => {
    const list = document.querySelector(selector);
    list.replaceChildren();
    (entries.length ? entries : [emptyMessage]).forEach((entry) => addText(list, "li", entries.length ? "" : "module-empty-item", entry));
  };
  populateList("#module-dialog-student", module.student || module.features || [], "No student workflow was specified in the supplied brief.");
  populateList("#module-dialog-staff", module.staff || [], "No staff workflow was specified in the supplied brief.");
  populateList("#module-dialog-safeguards", module.safeguards || [], "Define safeguards before implementation.");
  twinPreview.hidden = module.slug !== "digital-twin";
  if (module.slug === "digital-twin") {
    document.querySelector("#twin-selected-name").textContent = "Hostel Block B";
    document.querySelector("#twin-selected-copy").textContent = twinBuildingDescriptions["Hostel Block B"];
  }

  moduleDialog.showModal();
}

document.querySelectorAll("[data-twin-building]").forEach((button) => {
  button.addEventListener("click", () => {
    const building = button.dataset.twinBuilding;
    document.querySelector("#twin-selected-name").textContent = building;
    document.querySelector("#twin-selected-copy").textContent = twinBuildingDescriptions[building];
  });
});

moduleGrid.replaceChildren(...modules.filter((module) => module.group !== "Future concepts").map(renderModule));
futureGrid.replaceChildren(...modules.filter((module) => module.group === "Future concepts").map(renderModule));
document.querySelector("#module-dialog-close").addEventListener("click", () => moduleDialog.close());
moduleDialog.addEventListener("click", (event) => {
  if (event.target === moduleDialog) moduleDialog.close();
});

document.querySelector("#twin-launch-button").addEventListener("click", () => {
  moduleDialog.close();
  const campusNav = document.querySelector(".side-nav [data-view='campus']");
  if (campusNav) campusNav.click();
});
