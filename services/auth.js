import { getFirebaseClient } from "./firebase.js";

const CAMPUS_ROLES = new Set([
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

async function authenticateCampusUser(email, password) {
  const { auth, db, authSdk, firestoreSdk } = await getFirebaseClient();
  await authSdk.setPersistence(auth, authSdk.browserLocalPersistence);
  const credential = await authSdk.signInWithEmailAndPassword(auth, email, password);
  await authSdk.reload(credential.user);

  if (!credential.user.emailVerified) {
    await authSdk.signOut(auth);
    throw new Error("Verify your institutional email before signing in. Check your inbox for the Firebase verification email.");
  }

  const profileSnapshot = await firestoreSdk.getDoc(firestoreSdk.doc(db, "users", credential.user.uid));
  if (!profileSnapshot.exists()) {
    await authSdk.signOut(auth);
    throw new Error("This account has no campus profile yet. Contact your campus administrator; do not create a second account.");
  }

  const profile = profileSnapshot.data();
  if (!CAMPUS_ROLES.has(profile.role) || profile.email?.toLowerCase() !== credential.user.email?.toLowerCase()) {
    await authSdk.signOut(auth);
    throw new Error("The campus profile does not match this authenticated account. Contact your campus administrator.");
  }

  return { user: credential.user, profile };
}

export async function signInStudent(email, password) {
  const result = await authenticateCampusUser(email, password);
  if (result.profile.role !== "STUDENT") {
    const { auth, authSdk } = await getFirebaseClient();
    await authSdk.signOut(auth);
    throw new Error("This sign-in is for student accounts. Use your assigned campus staff account instead.");
  }
  return result;
}

export async function signInCampusUser(email, password) {
  return authenticateCampusUser(email, password);
}

export async function registerStudent(student) {
  const { auth, db, authSdk, firestoreSdk } = await getFirebaseClient();
  await authSdk.setPersistence(auth, authSdk.browserLocalPersistence);
  const credential = await authSdk.createUserWithEmailAndPassword(auth, student.email, student.password);

  try {
    await authSdk.updateProfile(credential.user, { displayName: student.fullName });
    await firestoreSdk.setDoc(firestoreSdk.doc(db, "users", credential.user.uid), {
      fullName: student.fullName,
      email: credential.user.email,
      studentId: student.studentId,
      department: student.department,
      program: student.program,
      studyYear: student.studyYear,
      hostel: student.hostel,
      role: "STUDENT",
      createdAt: firestoreSdk.serverTimestamp(),
    });
  } catch (error) {
    try {
      await authSdk.signOut(auth);
    } catch (signOutError) {
      throw new Error(`The Firebase account was created, but its student profile could not be saved and its session could not be closed. Do not register again. Contact an administrator. Profile error: ${error instanceof Error ? error.message : "unknown error"} Sign-out error: ${signOutError instanceof Error ? signOutError.message : "unknown error"}`);
    }
    throw new Error(`The Firebase account was created, but its student profile could not be saved. Do not register again. Check Firestore setup, then contact an administrator. ${error instanceof Error ? error.message : ""}`);
  }

  try {
    await authSdk.sendEmailVerification(credential.user);
  } catch (error) {
    try {
      await authSdk.signOut(auth);
    } catch (signOutError) {
      throw new Error(`The student profile was saved, but Firebase could not send the verification email and its session could not be closed. Contact an administrator. Email error: ${error instanceof Error ? error.message : "unknown error"} Sign-out error: ${signOutError instanceof Error ? signOutError.message : "unknown error"}`);
    }
    throw new Error(`The student profile was saved, but Firebase could not send the verification email. Use password reset or contact an administrator. ${error instanceof Error ? error.message : ""}`);
  }

  await authSdk.signOut(auth);
}

export async function requestPasswordReset(email) {
  const { auth, authSdk } = await getFirebaseClient();
  await authSdk.sendPasswordResetEmail(auth, email);
}

export async function signOutStudent() {
  const { auth, authSdk } = await getFirebaseClient();
  await authSdk.signOut(auth);
}
