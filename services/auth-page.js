import { isFirebaseConfigured } from "./firebase.js";
import { signInCampusUser } from "./auth.js";
import { startDemoSession } from "./demo-session.js";

const status = document.querySelector("#auth-status");
const signInForm = document.querySelector("#sign-in-form");
const submitButton = signInForm.querySelector("[data-auth-submit]");

function showStatus(message, kind = "info") {
  status.textContent = message;
  status.dataset.kind = kind;
  status.hidden = false;
}

function explainFirebaseError(error) {
  const messages = {
    "auth/invalid-credential": "Email or password is incorrect.",
    "auth/user-not-found": "No account was found for that email.",
    "auth/wrong-password": "Email or password is incorrect.",
    "auth/too-many-requests": "Too many attempts. Wait a while, then try again.",
    "auth/network-request-failed": "Firebase could not be reached. Check your connection and project setup.",
  };
  if (messages[error?.code]) return messages[error.code];
  return error instanceof Error ? error.message : "Sign-in could not be completed.";
}

if (!isFirebaseConfigured()) {
  showStatus("Local demo mode: enter any email and password to open the preview. This is not a real account; do not use a password you use elsewhere.", "demo");
  document.querySelector("#login-mode-note").textContent =
    "Demo access is only for previewing this website. Your password is not checked or saved, and this is not a secure student account.";
} else {
  document.querySelector("#login-mode-note").textContent =
    "Sign in with an existing campus account. Firebase verifies your credentials and assigned role; staff access depends on administrator-managed permissions.";
}

signInForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  submitButton.disabled = true;
  signInForm.setAttribute("aria-busy", "true");

  try {
    const form = new FormData(signInForm);
    const email = String(form.get("email")).trim();
    const password = String(form.get("password"));

    if (isFirebaseConfigured()) {
      await signInCampusUser(email, password);
    } else {
      startDemoSession();
    }

    window.location.assign("index.html");
  } catch (error) {
    showStatus(explainFirebaseError(error), "error");
    submitButton.disabled = false;
    signInForm.setAttribute("aria-busy", "false");
  }
});
