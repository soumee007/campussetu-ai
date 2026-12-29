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

## Implementation notes

The current platform keeps the existing static HTML/CSS/JavaScript frontend, FastAPI backend, and Firebase services rather than replacing them with a separate application. The activated grievance flow includes authenticated student submission and tracking, a restricted staff queue, status history, separate identity records, and audit events for status changes and privileged identity access.

Still requiring institutional and production configuration: Firebase credentials and rules deployment, assigned staff profiles, department routing, secure general-grievance evidence uploads, notifications, appeals workflow, independent oversight, feedback, data-retention policy, accessibility review, and production monitoring. The signed-in anonymous mode remains account-linked for tracking and must not be represented as metadata-free anonymity.
