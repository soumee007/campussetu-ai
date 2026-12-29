import { getFirebaseClient, isFirebaseConfigured } from "./firebase.js";
import { signOutStudent } from "./auth.js";
import { clearDemoSession, hasDemoSession } from "./demo-session.js";

const root = document.documentElement;
const gateStatus = document.querySelector("#auth-gate-status");
const portalRoles = new Set([
  "STUDENT",
  "FACULTY",
  "WARDEN",
  "COUNSELLOR",
  "LIBRARIAN",
  "PLACEMENT_OFFICER",
  "MAINTENANCE_OFFICER",
  "IT_SECURITY_OFFICER",
  "CAMPUS_SECURITY",
  "DEPARTMENT_OFFICER",
  "HOD",
  "DEAN",
  "GRIEVANCE_COMMITTEE",
  "SUPER_ADMIN",
]);

function showGate(message) {
  root.classList.remove("auth-pending", "preview-only", "auth-signed-in");
  root.classList.add("auth-required");
  delete window.CAMPUSSETU_CURRENT_USER;
  document.querySelector("#grievance-desk-nav").hidden = true;
  window.dispatchEvent(new CustomEvent("campussetu:auth-change", { detail: { user: null } }));
  if (message) {
    gateStatus.textContent = message;
    gateStatus.hidden = false;
  }
}

function showWorkspace(profile, user) {
  root.classList.remove("auth-pending", "auth-required");
  root.classList.add("auth-signed-in");
  const fullName = profile.fullName || user.displayName || "Student";
  const initials = fullName.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
  document.querySelector("#profile-name").textContent = fullName;
  const isStudent = profile.role === "STUDENT";
  const roleLabel = profile.role.replaceAll("_", " ");
  document.querySelector("#profile-meta").textContent = isStudent
    ? `${profile.studentId || "Student"} · ${profile.department || "Campus account"}`
    : `${roleLabel} · Authorized staff`;
  document.querySelector(".workspace-label").textContent = isStudent ? "STUDENT SPACE" : "CAMPUS STAFF";
  document.querySelector("#workspace-context").textContent = isStudent ? "Student space" : "Campus staff";
  window.CAMPUSSETU_CURRENT_USER = { uid: user.uid, role: profile.role, displayName: fullName };
  document.querySelector("#grievance-desk-nav").hidden = ![
    "DEPARTMENT_OFFICER",
    "HOD",
    "DEAN",
    "GRIEVANCE_COMMITTEE",
    "SUPER_ADMIN",
  ].includes(profile.role);
  document.querySelector("#profile-avatar").textContent = initials || "ST";
  document.querySelector("#top-avatar").textContent = initials || "ST";
  document.querySelector("#top-avatar").setAttribute("aria-label", fullName);
  document.querySelector("#greeting").textContent = `Welcome, ${fullName}.`;
  document.querySelector("#sign-out").hidden = false;
  document.querySelector("#login-nav").hidden = true;
  document.querySelector("#preview-mode-label").textContent = isStudent
    ? "FIREBASE SIGN-IN · ACCOUNT"
    : `STAFF ACCESS · ${roleLabel}`;
  window.dispatchEvent(new CustomEvent("campussetu:auth-change", { detail: { user: window.CAMPUSSETU_CURRENT_USER } }));
}

function showDemoWorkspace() {
  root.classList.remove("auth-pending", "auth-required", "auth-signed-in");
  root.classList.add("preview-only");
  delete window.CAMPUSSETU_CURRENT_USER;
  document.querySelector("#grievance-desk-nav").hidden = true;
  document.querySelector("#profile-name").textContent = "Demo Student";
  document.querySelector("#profile-meta").textContent = "Local demo · not authenticated";
  document.querySelector("#profile-avatar").textContent = "DS";
  document.querySelector("#top-avatar").textContent = "DS";
  document.querySelector("#top-avatar").setAttribute("aria-label", "Demo Student");
  document.querySelector("#greeting").textContent = "Welcome to your preview.";
  document.querySelector("#sign-out").hidden = false;
  document.querySelector("#login-nav").hidden = true;
  document.querySelector("#preview-mode-label").textContent = "LOCAL DEMO · NOT AUTHENTICATED";
  window.dispatchEvent(new CustomEvent("campussetu:auth-change", { detail: { user: null } }));
}

document.querySelector("#continue-preview").addEventListener("click", () => {
  clearDemoSession();
  root.classList.remove("auth-pending", "auth-required", "auth-signed-in");
  root.classList.add("preview-only");
  document.querySelector("#sign-out").hidden = true;
  document.querySelector("#login-nav").hidden = false;
  document.querySelector("#preview-mode-label").textContent = "PILOT PREVIEW";
  delete window.CAMPUSSETU_CURRENT_USER;
  document.querySelector("#grievance-desk-nav").hidden = true;
  window.dispatchEvent(new CustomEvent("campussetu:auth-change", { detail: { user: null } }));
});

document.querySelector("#sign-out").addEventListener("click", async () => {
  if (!isFirebaseConfigured()) {
    clearDemoSession();
    showGate("Demo session ended. Sign in again to reopen the local preview.");
    return;
  }

  try {
    await signOutStudent();
    showGate("You have signed out.");
  } catch (error) {
    const message = error instanceof Error ? error.message : "Could not sign out of Firebase.";
    gateStatus.textContent = message;
    gateStatus.hidden = false;
  }
});

if (!isFirebaseConfigured()) {
  if (hasDemoSession()) {
    showDemoWorkspace();
  } else {
    showGate("Use the basic sign-in form to open the local demo. Any email and password work; no account is created.");
  }
} else {
  getFirebaseClient()
    .then(({ auth, authSdk, db, firestoreSdk }) => {
      authSdk.onAuthStateChanged(auth, async (user) => {
        if (!user) {
          showGate("Sign in with your verified student account to open the student workspace.");
          return;
        }
        if (!user.emailVerified) {
          try {
            await authSdk.signOut(auth);
            showGate("Verify your institutional email before opening the student workspace.");
          } catch (error) {
            showGate(`The unverified session could not be closed: ${error instanceof Error ? error.message : "unknown error"}`);
          }
          return;
        }
        try {
          const profile = await firestoreSdk.getDoc(firestoreSdk.doc(db, "users", user.uid));
          if (!profile.exists()) {
            await authSdk.signOut(auth);
            showGate("A student profile was not found for this account. Contact your campus administrator.");
            return;
          }
          const data = profile.data();
          if (!portalRoles.has(data.role) || data.email?.toLowerCase() !== user.email?.toLowerCase()) {
            await authSdk.signOut(auth);
            showGate("This account does not have a valid campus profile or assigned role.");
            return;
          }
          showWorkspace(data, user);
        } catch (error) {
          showGate(`Firebase profile could not be loaded: ${error instanceof Error ? error.message : "unknown error"}`);
        }
      }, (error) => showGate(`Firebase authentication state could not be read: ${error instanceof Error ? error.message : "unknown error"}`));
    })
    .catch((error) => showGate(error instanceof Error ? error.message : "Firebase could not be initialized."));
}
