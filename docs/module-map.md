# CAMPUSSETU AI module map

This map combines the supplied module brief with the current incremental implementation. A listed workflow is usable only when its required Firebase services and campus roles are configured.

## Campus Threat Intelligence Centre

This is a shared service concept across PhishingGuard, IdentityGuard, CareerGuard, and CampusPulse—not a sixteenth module. The website contains a defensive UI demonstration with synthetic signals, sample source provenance, confidence labels, correlation relationships, review assignment, and temporary notes. It makes no external requests and does not scan domains, check credentials, access illicit content, or connect to provider feeds.

Every record and relationship in the demonstration is invented. An underground mention is shown only as a sanitized summary and remains an unverified claim. Starting a review changes only the in-memory demo state; it does not create a real incident, investigation, assignment, or audit record.

## Module showcase

The general grievance centre now has authenticated student intake and tracking, a restricted staff review queue, status history, and separate identity access. PhishingGuard, IdentityGuard, EvidenceVault, SafeCampus SOS, and CareerGuard have dedicated frontend workspaces and authenticated API implementations. HostelCare has a browser-local workflow preview; its Warden desk is not a staff-authorized dashboard. The Digital Twin is an interactive CSS isometric illustration with sample building selection, not a Three.js model, verified campus map, sensor feed, or source of campus analytics. Other module cards remain outlines.

## Shared intelligence service

The briefs call for CAMPUSMIND to provide explainable classification, department and priority suggestions, duplicate detection, and multilingual understanding. It is not implemented or connected. The existing complaint form's on-device keyword hint is only a preview rule and is not CAMPUSMIND.

## API contract in the supplied brief

All paths below are prefixed with `/api/v1`. Implemented backend workflows authenticate Firebase ID tokens, authorize the account's Firestore profile role, and persist module cases with audit records. Live Firebase persistence and private object storage have not been verified in this local setup because project credentials and storage bucket are not configured. Other entries remain design references.

| Module | Routes | Collections |
| --- | --- | --- |
| Student Grievance Centre | `POST/GET /grievances`, `GET /grievances/assignees`, `POST /grievances/{id}/status`, `GET /grievances/{id}/history`, restricted `GET /grievances/{id}/identity` | `grievances`, `grievance_access`, `grievance_identity`, `grievance_history`, `audit_logs` |
| HostelCare 360 | `/hostel/issues`, `/hostel/assign` | `hostel_issues` |
| ScholarTrack AI | `/scholarships`, `/scholarships/applications` | `scholarships`, `scholarship_applications` |
| CareerGuard AI | `POST/GET /career/reports`, `POST /career/review` | `career_reports`, `audit_logs` |
| PhishingGuard | `POST /phishing/analyze`, `POST/GET /phishing/reports`, `POST /phishing/status` | `phishing_reports`, `audit_logs` |
| IdentityGuard | `POST/GET /identity/reports`, `POST /identity/review` | `identity_cases`, `audit_logs` |
| Campus Digital Twin | `/campus/buildings`, `/campus/hotspots` | `campus_buildings`, `campus_locations` |
| AcademicTrust | `/academic/cases`, `/academic/respond` | `academic_cases` |
| InfraMind AI | `/infrastructure/assets`, `/infrastructure/issues` | `infrastructure_assets`, `maintenance_records` |
| EvidenceVault | `POST /evidence/cases/{workspace}/{case_id}/files`, `GET /evidence/cases/{workspace}/{case_id}`, `GET /evidence/{id}/download`, `GET /evidence/{id}/verify` | private Firebase Storage objects, `evidence_records`, `audit_logs` |
| SafeCampus SOS | `POST/GET /safety/incidents`, `POST /safety/respond`, `GET /safety/incidents/{id}/history` | `safety_incidents`, `audit_logs` |
| AccessAble Campus | `/accessibility/reports`, `/accessibility/locations` | `accessibility_reports` |
| LostLink Campus | `/lost-found/items`, `/lost-found/claims` | `lost_found_items`, `lost_found_claims` |
| MindCare AI | `/wellbeing/requests`, `/wellbeing/appointments` | `wellbeing_requests` |

## Additional modules in the supplied expansion brief

LibraryConnect and CampusPulse Intelligence have feature descriptions but no implemented backend workflow.

DigitalNotice Trust, FeeGuard, LabSafe AI, TransportTrack, CanteenQuality, GreenCampus, EventSafe, and ResearchRights are listed as future concepts only.

## Security posture and remaining requirements

- Enforce authorization in the backend and Firestore rules, not only in the UI.
- Keep grievance ownership links separate from case content; restrict identity retrieval to the grievance committee and audit that read.
- Let the grievance committee triage and assign cases; department staff may access only cases assigned to their own account. Restrict social-concern and student-welfare cases to the committee.
- Signed-in anonymous grievance mode is reviewer-facing only: the account link remains in a separate private record for tracking and platform metadata may identify the reporter.
- General grievance evidence upload, notifications, appeals, feedback, department routing, and configurable deadlines are not implemented.
- Keep counselling records separate and counsellor-only.
- Restrict sensitive incident and evidence records; log evidence access.
- Use server timestamps and backend-only audit records for privileged changes. Immutable/WORM audit retention is not configured.
- Aggregate and suppress small groups in campus analytics.
- Verify campus map locations; do not invent coordinates or sensor values.
- Configure and verify Firebase, Storage IAM, institutional role provisioning, and production monitoring before using this as an operational campus service.

The included `firestore.rules` protects student profile documents and denies browser access to other Firestore documents. `storage.rules` denies direct browser access to evidence objects. Server-side Firebase Admin access bypasses these client rules, so API role checks and IAM restrictions are essential. Evidence uploads are limited to 10 MB, check the extension, MIME type, and basic file signature/text encoding, and are SHA-256 hashed. Downloads and integrity checks create audit events. Hash matches confirm consistency with a stored value, not authenticity or truth.

Identity and Career reviews require a human decision; rule hints do not accuse a person or organization. SafeCampus SOS never equates report creation with acknowledgement or dispatch. No verified campus emergency contact directory has been configured, so the frontend asks users in immediate danger to contact a trusted local emergency service directly.
