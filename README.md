# CAMPUSSETU AI

A responsive campus grievance website concept with a simple student sign-in page, optional Firebase authentication, and a transparent expansion-module catalog.

**Developed by Harsh Kumar and Soumee Maity.**

## Run locally

Serve this folder over HTTP; browser module imports do not work reliably from `file://`.

```powershell
python -m http.server 8765
```

Open `http://127.0.0.1:8765`. Alternatively, use VS Code Live Server. No build step is required. The local demo sign-in works without Firebase; configured Firebase sign-in loads its SDK from Google's CDN.

The supplied CAMPUSSETU logo is included as `assets/campussetu-logo.png` and used on the student sign-in and workspace screens.

## Sign in

With the blank Firebase config, enter any valid email address and non-empty password to open the local demo. This is not authentication: the password is neither checked nor saved, and the session only lasts for the current browser tab. Do not enter a password you use elsewhere or any sensitive information. The dashboard uses illustrative data only.

To enable real Firebase sign-in instead:

1. Create a Firebase Web App and enable **Authentication → Email/Password**.
2. Add the public Web App values (`apiKey`, `authDomain`, `projectId`, `storageBucket`, `messagingSenderId`, and `appId`) to `firebase-config.js`.
3. Add the local development URL and deployed site URL to Firebase Authentication's authorized domains.
4. Create a Firestore database and deploy `firestore.rules`.
5. Verify the configured email domain with the institution before using real student identities. No institutional domain was supplied, so this prototype does not enforce one.

The Firebase Web App configuration is client configuration, not a service-account key. Never put a Firebase Admin service-account JSON file or private key in this frontend. Do not loosen the Firestore rules to make a failed signup pass.

The Firebase CLI configuration points to `firestore.rules`, `firestore.indexes.json`, and `storage.rules`. After selecting the correct Firebase project with the CLI, deploy the rules and indexes with `firebase deploy --only firestore:rules,firestore:indexes,storage`. Before enabling evidence uploads, also ensure the Cloud Storage bucket is not public, enable uniform bucket-level access, and grant the backend identity only the required bucket permissions. Firebase Storage rules do not restrict access granted directly through broad Google Cloud IAM permissions.

The basic login page signs in existing Firebase student accounts when Firebase is configured. Registration is not exposed in this basic login page.

## Module expansion

The dashboard's **Campus modules** view catalogs 15 core modules and eight additional concepts. The general grievance centre now has authenticated submission, owner-scoped tracking, a restricted staff review queue, status history, and audited identity access; it uses the existing FastAPI and Firebase stack. PhishingGuard, IdentityGuard, EvidenceVault, SafeCampus SOS, and CareerGuard also have authenticated API workflows and dedicated screens; HostelCare has a browser-local workflow preview; the Digital Twin is an interactive isometric CSS illustration. Other cards remain outlines. The map is not a Three.js scene or a verified campus map. See [docs/module-map.md](./docs/module-map.md).

PhishingGuard has an interactive workspace for rule-based URL/message review, local `.eml` reading, and human-review report intake. Analysis never opens a submitted URL or uses external reputation feeds. IdentityGuard supports impersonation reports and security-staff review; CareerGuard records placement concerns with non-accusatory local hints and human decisions; SafeCampus SOS records incidents and staff acknowledgement/assignment/resolution; EvidenceVault validates small files, stores them privately through the backend, hashes them, and audits access. These protected workflows require configured Firebase Authentication, Firestore, Firebase Storage, and staff profiles. With Firebase unconfigured, sensitive reports and evidence are not stored in the browser and cannot be submitted. Module screens do not display route or collection implementation names.

The **Threat centre** is a shared service preview, not a sixteenth module. It demonstrates triage, provenance, confidence, assignment, review notes, and an illustrative relationship graph using synthetic examples. It does not scan domains, inspect credentials, access dark-web sources, call threat providers, or confirm incidents. Demo actions remain in memory only and are cleared when the page is left.

The included `firestore.rules` allows students to access only their own profile and denies browser access to module records. The API uses Firebase Admin credentials for server-side Firestore and Storage access. `storage.rules` denies direct browser access to evidence objects; the API authorizes case owners and assigned reviewer roles before download.

## Preview-only behavior

Overview, sample reports, Campus Pulse, and the unauthenticated general report form are illustrative frontend features. Preview reports stay in this browser and are not uploaded, monitored, encrypted as evidence, or visible to campus staff. With Firebase configured, a verified student account submits general grievances to the authenticated API; authorized department and grievance committee roles use the separate review desk. Anonymous mode hides identity from the case queue but retains an account link for private tracking; platform metadata may still identify the reporter, so this is not metadata-free anonymity. Only the grievance committee can retrieve identified/confidential contact email, and each retrieval is audited. General grievance evidence upload, notifications, appeals, and resolution feedback are not yet active. Protected module forms do not fall back to local storage. The general routing suggestion is a small keyword rule, not an AI model. The campus map is illustrative and not live.

## FastAPI backend

The backend is incremental and contains authenticated grievance, HostelCare, PhishingGuard, IdentityGuard, EvidenceVault, SafeCampus SOS, and CareerGuard workflows. It does not replace the static frontend. Live Firebase persistence is unavailable until project, credential, and bucket settings are configured.

Install the declared Python dependencies:

```powershell
python -m pip install -r requirements.txt
```

Start the API with an available local port:

```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 55964
```

Verified local endpoints:

- Frontend: `http://127.0.0.1:8765`
- API health: `http://127.0.0.1:55964/health`
- API documentation: `http://127.0.0.1:55964/docs`
- Firestore readiness: `http://127.0.0.1:55964/ready`

Health is not the same as Firebase readiness. Configure `CAMPUSSETU_FIREBASE_PROJECT_ID`, `CAMPUSSETU_FIREBASE_STORAGE_BUCKET`, and Firebase Application Default Credentials before using protected workflows or `/ready`. Keep service-account files outside the repository. Set `CAMPUSSETU_API_BASE_URL` in `firebase-config.js` to the backend origin used by the browser.

The grievance workflow accepts submissions from verified students and lists only each student's own records. The grievance committee can triage the queue; department officers, HODs, deans, and super administrators see only cases assigned to their own account. Status transitions are validated server-side; status history and audit records are written with each accepted submission or update. Only grievance committee members may retrieve non-anonymous reporter email, and that sensitive read is audited. Anonymous submissions are still linked to the account in a separate private access record to support tracking; do not describe them as fully anonymous.

The general grievance form does not upload its selected file. If a file is selected while submitting a connected grievance, the submission is rejected until secure general-case evidence association is implemented. No report is saved unless the authenticated API confirms success.

Grievance API operations:

- `POST` / `GET /api/v1/grievances` — student submission and owner-scoped tracking; authorized staff use the review queue.
- `GET /api/v1/grievances/assignees` — eligible staff list for grievance committee assignment.
- `POST /api/v1/grievances/{case_id}/status` — validated staff status changes with a student-visible update.
- `GET /api/v1/grievances/{case_id}/history` — owner or authorized reviewer status timeline.
- `GET /api/v1/grievances/{case_id}/identity` — grievance committee only; every identity read is audited.

Social-concern and student-welfare cases are hidden from general department queues and may only be assigned to grievance committee members. The grievance committee selects a verified staff profile when assigning a case. Use institution-approved case routing and privacy policy before production use.

## Research references

The supplied project references, comparative design analysis, implementation gaps, and recommended next steps are documented in [docs/research-references.md](./docs/research-references.md). They are research pointers only; this project does not copy their source code or branding.

The HostelCare API currently provides:

- `POST /api/v1/hostel/issues`
- `GET /api/v1/hostel/issues`
- `GET /api/v1/hostel/issues/{issue_id}`
- `POST /api/v1/hostel/assign`
- `POST /api/v1/hostel/status`

PhishingGuard API:

- `POST /api/v1/phishing/analyze` performs text-only local checks and reports that no external lookup occurred.
- `POST /api/v1/phishing/reports` stores a student report in Firestore.
- `GET /api/v1/phishing/reports` returns only the student's reports or all reports to IT Security Officers and Super Admins.
- `POST /api/v1/phishing/status` allows IT Security Officers and Super Admins to update a case and write an audit event.

IdentityGuard API:

- `POST` / `GET /api/v1/identity/reports` submit and list a student's own reports; IT Security Officers and Super Admins can review the queue.
- `POST /api/v1/identity/review` records a human decision, findings, and audit reason.

CareerGuard API:

- `POST` / `GET /api/v1/career/reports` submit and list reports; Placement Officers and Super Admins can review the queue.
- `POST /api/v1/career/review` records the authorized human decision. Local payment/urgency hints never make an accusation.

SafeCampus SOS API:

- `POST` / `GET /api/v1/safety/incidents` submit and list incidents; Campus Security and Super Admins can review the queue.
- `POST /api/v1/safety/respond` records acknowledgement, self-assignment, or resolution. A submission does not indicate acknowledgement or dispatch.
- `GET /api/v1/safety/incidents/{case_id}/history` returns authorized follow-up audit history.

EvidenceVault API:

- `POST /api/v1/evidence/cases/{workspace}/{case_id}/files` validates and stores a file (10 MB maximum; PDF, PNG, JPEG, TXT, or EML) and records its SHA-256 hash.
- `GET /api/v1/evidence/cases/{workspace}/{case_id}` lists authorized metadata.
- `GET /api/v1/evidence/{evidence_id}/download` authorizes and audits a private download.
- `GET /api/v1/evidence/{evidence_id}/verify` checks that the current file matches its stored hash; a match does not establish authenticity or truth.

Student issue creation and reads are restricted to the authenticated creator. Warden and Super Admin roles may assign work only to an account with the `MAINTENANCE_OFFICER` role. Assignment writes the issue and an audit event in one Firestore batch. New reporting modules similarly restrict student reads to the reporter and staff review to their module roles. A verified emergency contact directory has not been configured; SafeCampus SOS is not a dispatch service.

Run the focused API tests:

```powershell
python -m pytest backend/tests -q
```

Do not place a Firebase Admin private key in the frontend or repository. Firestore module data must remain denied to ordinary browser clients until suitable rules and server-only audit controls are deployed.
