const firebaseVersion = "11.10.0";
const requiredConfigKeys = ["apiKey", "authDomain", "projectId", "appId"];

export function isFirebaseConfigured() {
  const config = window.CAMPUSSETU_FIREBASE_CONFIG;
  return Boolean(config && requiredConfigKeys.every((key) => typeof config[key] === "string" && config[key].trim()));
}

let clientPromise;

export function getFirebaseClient() {
  if (!isFirebaseConfigured()) {
    return Promise.reject(new Error("Firebase is not configured. Add the Firebase Web App settings in firebase-config.js."));
  }

  if (!clientPromise) {
    clientPromise = Promise.all([
      import(`https://www.gstatic.com/firebasejs/${firebaseVersion}/firebase-app.js`),
      import(`https://www.gstatic.com/firebasejs/${firebaseVersion}/firebase-auth.js`),
      import(`https://www.gstatic.com/firebasejs/${firebaseVersion}/firebase-firestore.js`),
    ]).then(([appSdk, authSdk, firestoreSdk]) => {
      const app = appSdk.getApps().length
        ? appSdk.getApp()
        : appSdk.initializeApp(window.CAMPUSSETU_FIREBASE_CONFIG);
      const auth = authSdk.getAuth(app);
      const db = firestoreSdk.getFirestore(app);

      return { app, auth, db, authSdk, firestoreSdk };
    }).catch((error) => {
      clientPromise = undefined;
      throw new Error(`Firebase SDK could not be loaded: ${error instanceof Error ? error.message : "unknown error"}`);
    });
  }

  return clientPromise;
}
