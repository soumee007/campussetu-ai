# Grievance platform research references

These links and summaries were supplied as design references for CAMPUSSETU AI. They are pointers for further research, not an independent security, feature, or license audit. The application is an original implementation and does not copy repository code or branding.

## Student grievance projects

- [PiyushTechie — Grievance System](https://github.com/PiyushTechie/Grievance-System)
- [Shazam213 — Grievance Management System](https://github.com/Shazam213/Grievance-Management-System)
- [Viraj Bhutada — Students Grievance Management System](https://github.com/virajbhutada/students-grievance-management-system)
- [Saurav Shrivastav — Student Grievance Portal](https://github.com/Saurav-Shrivastav/Student-Grievance-Portal)
- [COPS IIT BHU — Grievance Portal](https://github.com/COPS-IITBHU/Grievance-Portal)
- [Students Grievance Management System README](https://github.com/virajbhutada/students-grievance-management-system/blob/main/README.md)

Review the source repositories and their current licenses directly before reusing any code or assets.

## Institutional process reference

- [Insight IIT Bombay — Student Grievance Redressal Committee](https://insightiitb.org/student-grievance-redressal-committee-a-new-way-to-get-your-grievances-resolved/)

Any committee names, timelines, appeal rights, and responsibilities must be verified against the deploying institution's approved policies. The application does not assert that a particular college has the committees or response deadlines described in outside articles.

## Analysis of the supplied research brief

The recommendations below synthesize the supplied brief and its links for this project. They are product-design guidance, not a source-code audit of the linked repositories. Repository descriptions and technologies mentioned in the brief have not been independently verified; inspect the current source and license before relying on them or reusing anything.

### What to take from the references

| Reference | Useful design question | Project decision |
| --- | --- | --- |
| [PiyushTechie — Grievance System](https://github.com/PiyushTechie/Grievance-System) | How should a report move through an accountable intake and review lifecycle? | Keep status changes explicit, validated on the server, and visible in a per-case history. |
| [Shazam213 — Grievance Management System](https://github.com/Shazam213/Grievance-Management-System) | How can privacy be made a system property rather than a form option? | Keep reporter access links and identity separate from case content; describe the limits of signed-in anonymous reporting. |
| [Viraj Bhutada — Students Grievance Management System](https://github.com/virajbhutada/students-grievance-management-system) | How should a campus coordinate cases across departments? | Use institution-approved routing and least-privilege assignment rather than exposing every case to all staff. |
| [Saurav Shrivastav — Student Grievance Portal](https://github.com/Saurav-Shrivastav/Student-Grievance-Portal) | How can the student experience stay usable while staff tools remain distinct? | Preserve the existing student workspace and keep staff review behind backend role checks. |
| [COPS IIT BHU — Grievance Portal](https://github.com/COPS-IITBHU/Grievance-Portal) | What needs to change when a grievance process operates at institute scale? | Treat roles, committee membership, escalation paths, and reporting as institution-configurable policy, not universal assumptions. |
| [Insight IIT Bombay — SGRC article](https://insightiitb.org/student-grievance-redressal-committee-a-new-way-to-get-your-grievances-resolved/) | What governance and independent-review questions should software support? | Design for authorized review, documented reasons, and possible escalation; verify actual committees, deadlines, and appeal rights with each institution. |

These are lenses for evaluating and improving CAMPUSSETU AI, not evidence that the references implement every listed capability. No code or branding from them is included in this project.

### Product and architecture assessment

The strongest idea in the brief is a complete, explainable process—not a complaint form with a dashboard. A student should be able to submit without knowing campus reporting lines, understand who may see the report, follow human-reviewed status changes, and know how to seek further review when an institution has an approved process.

The most important architecture decisions for this repository are:

1. **Keep the current stack.** The project already uses a static HTML/CSS/JavaScript client, FastAPI, and Firebase. Replacing it with Next.js, PostgreSQL, or Supabase just to match a reference prompt would create migration risk without first fixing the operational blocker: Firebase is not configured in the current environment.
2. **Make privacy enforceable server-side.** The current grievance service separates the owner link and identity record, restricts identity retrieval to the grievance committee, limits non-committee staff to assigned cases, and reserves sensitive social-concern/student-welfare cases for committee review. UI labels alone would not provide these protections.
3. **Describe anonymity precisely.** The signed-in anonymous option omits the separate identity record and hides identity from reviewers, but retains a private account link for tracking. It is not metadata-free or a promise of complete anonymity.
4. **Keep decisions human-owned.** The existing workflow records human status updates. Future classification, routing, duplicate suggestions, or summaries must remain optional recommendations with visible uncertainty and a human decision; they must not judge credibility or automatically reject, merge, assign, or close cases.
5. **Treat governance as configuration.** Committee names, jurisdiction, response deadlines, appeal rights, record-retention periods, and emergency contacts must come from an institution's approved policies. Do not copy one institution's described structure as if it applied everywhere.
6. **Separate evidence and communications from ordinary case data.** Evidence requires private storage, content validation, authorized download, retention rules, and access audits. Messaging and notifications need authenticated recipients and server-side authorization; they are not implemented for general grievances yet.
7. **Publish only defensible aggregates.** Public transparency metrics should be computed from verified persisted cases, define their denominator and time window, omit identifying descriptions, and suppress small groups that could reveal a reporter. Current Campus Pulse charts are illustrative and must not be presented as institutional findings.

### Current implementation versus requested vision

**Already implemented in code:** authenticated student grievance submission and owner-scoped tracking; restricted staff queue and assignment; human status transitions and history; separate identity storage with committee-only audited access; special handling for sensitive categories; input validation and redaction. These protected paths require Firebase configuration and have not been verified against a live campus project.

**Not yet available for general grievances:** configured institutional policy and routing; appeals as a student submission workflow; independent-review and conflict-of-interest records; case messaging; notifications; configurable deadlines/reminders; general grievance evidence association; resolution feedback; verified public statistics; operational AI analysis; multilingual service behavior; production deployment and institutional security/accessibility review.

**Important distinction:** the presence of a status value such as `APPEALED` in the workflow model is not a complete appeals process. A complete appeal needs an intake action, eligibility/policy rules, an independent authorized reviewer, a decision record, communications, and tests.

### Recommended next implementation order

1. **Operational readiness:** configure the institution's Firebase project, server credentials, Storage bucket, authorized origins, Firestore indexes/rules, and staff profiles; verify `/ready` and protected routes with test accounts.
2. **Workflow governance:** agree on approved categories, routing, status definitions, service targets, sensitive-case handling, escalation, appeals, conflicts of interest, retention, and audit review before encoding policy.
3. **Student follow-up:** implement backend-backed clarification messages, notification preferences/delivery, and appeal submission only after the policy and reviewer model are defined.
4. **Evidence and resolution quality:** associate general-grievance evidence with cases, enforce private access and retention, then add a voluntary post-resolution feedback flow.
5. **Responsible intelligence:** add opt-in, permission-scoped recommendations only after defining provider/data controls, uncertainty, human approval, evaluation, and safe unavailable behavior.
6. **Transparency and accessibility:** replace sample charts only with validated aggregate queries; document metric definitions, suppress identifying cohorts, and test keyboard, screen-reader, mobile, and low-bandwidth use.

## Implementation notes

The current platform keeps the existing static HTML/CSS/JavaScript frontend, FastAPI backend, and Firebase services rather than replacing them with a separate application. The activated grievance flow includes authenticated student submission and tracking, a restricted staff queue, status history, separate identity records, and audit events for status changes and privileged identity access.

Still requiring institutional and production configuration: Firebase credentials and rules deployment, assigned staff profiles, department routing, secure general-grievance evidence uploads, notifications, appeals workflow, independent oversight, feedback, data-retention policy, accessibility review, and production monitoring. The signed-in anonymous mode remains account-linked for tracking and must not be represented as metadata-free anonymity.
