const demoSessionKey = "campussetu-local-demo-session";

export function hasDemoSession() {
  return sessionStorage.getItem(demoSessionKey) === "active";
}

export function startDemoSession() {
  sessionStorage.setItem(demoSessionKey, "active");
}

export function clearDemoSession() {
  sessionStorage.removeItem(demoSessionKey);
}
