# EDU_ONE Comprehensive Product Audit

Audit date: 1 December 2026
Repository: `Bharath496/EDU_ONE`
Audit branch: `know-envi-rebuild`
Scope: repository source and current product documentation. This is a source-level audit, not a claim of a completed independent penetration test or live end-to-end test.

## Product identity and authority model

EDU_ONE is a multi-institution college workspace. The platform owner and each institution's administrator are different principals with different authentication, data scope and responsibilities.

The founder's requested display identity is:
- Name: Bharath
- Email: k.bharath6474@gmail.com
- Display title: Founder & Chief Authorizer
- System role: Platform Owner (also called Platform Super Admin in technical permissions)
- Scope: platform-wide controls and institution authorization; no automatic right to inspect private student, staff, academic or financial records inside a college.

The display title "Chief Authorizer" is not itself a permission. The server-side system role must be a distinct platform principal. It must not be implemented as a College Admin role, and it must not be stored as an ordinary institution user whose access depends on an institution code.

## Source audit findings

### Critical architecture gaps

1. **Platform Owner identity and authentication are not implemented.** The current `User` model requires an `institution_id`. Institutional login requires an institution code. A platform owner therefore has no separate platform-level login/account lifecycle.
2. **Platform Super Admin permissions are only policy primitives.** `authorization.py` declares `Super Admin` grants for platform permissions, but its authorization logic deliberately refuses implicit institution access. The source does not yet provide the complete platform-owner authentication, institution lifecycle and cross-tenant platform operations needed to use those grants.
3. **College onboarding/authorization is missing.** Public registration is for people requesting an account at an already-active institution. It is not an application process for a college to join EDU_ONE. There is no complete institution application → owner review → approval/rejection → tenant provisioning → College Admin invitation/activation workflow.
4. **The platform administration store is still demo data.** `apps/web/lib/platform-store.ts` contains fictional tenants/users, browser-persisted state and demo reset behaviour. It must not be treated as the source of truth for real institutions.
5. **Documentation and deployment descriptions conflict.** README describes EDU_ONE as a portfolio/demo app and GitHub Pages static export with browser-local data. Recent operational context also has a deployed Vercel frontend/API and a PostgreSQL-backed institutional API. The product needs one accurate source-of-truth deployment guide and explicit separation between any public marketing surface and authenticated institutional workspace.
6. **The current demo Super Admin UI is not a production Platform Owner console.** Do not expose fake institution, user, plan or revenue metrics as real platform information.

### Existing institutional foundation to preserve

The source includes a tenant-aware PostgreSQL model, Alembic migrations through revision 0019, password hashing, short-lived access tokens, hashed rotating refresh sessions, persistent registration/login throttling, institution-code-based registration options, pending/approved/rejected user registration, verified parent/student links, audit events, server-side role permissions and department/class/course scopes.

The institutional API also contains modules for academic structure, courses/enrolments, attendance, exams, marks/results, grading/GPA, hall tickets/seating, assignments/private files, fees/payment verification requests, library, notices/read receipts, support, timetable/calendar, placements, leave and HR. Preserve these working capabilities while replacing demo-only platform paths.

The source audit does not independently re-run the full test suite. Historical CI checkpoints in project documentation must be treated as checkpoint-specific, not proof that the current checkout or production deployment passes every check.

## Role-by-role user journey and needs

### 1. Platform Owner / Founder & Chief Authorizer

**Goal:** operate EDU_ONE as a service and decide which institutions are allowed to use it.

Required:
- Separate platform login, session lifecycle, recovery and MFA; no institution code required.
- Platform dashboard with real institution/application/account/health metrics and clear freshness timestamps.
- Institution applications inbox with review notes, evidence/document review, approve, reject, request changes and audit history.
- Approval creates an institution tenant in a pending-setup state; it does not fabricate students or staff.
- Invite the first College Admin through a single-use, expiring, email-verified invitation; force password setup.
- Suspend/reactivate institutions with reason, effective date and notification; preserve records and audit trail.
- Manage platform staff with least-privilege roles; require MFA for privileged roles.
- Plan/feature entitlement controls only when billing rules are actually implemented.
- Platform-wide operational status, failed jobs, support escalation, storage usage and service health.
- Audit trail for every privileged action, with actor, target, timestamp, reason and before/after values where safe.
- Break-glass support access must be time-limited, explicitly approved, read-only by default and fully audited. No silent impersonation.
- Owner account bootstrap must be one-time, verified and idempotent; never expose a default password or allow public signup for this role.

Not allowed by default: browsing student profiles, marks, attendance, fees, parent data, assignment files or private messages merely because the user owns the platform.

### 2. College applicant / institution representative

**Goal:** request EDU_ONE access for a real institution.

Required:
- Public "Apply your institution" flow separate from student/staff signup.
- Institution legal/display name, institution type, official domain/contact, address, affiliation/accreditation identifiers where applicable, authorized representative and requested plan.
- Clear privacy notice and consent; secure evidence upload with file restrictions.
- Application reference number, status tracking and request-for-information workflow.
- Duplicate detection and human review; no automatic activation solely because a form was submitted.
- Approval terms and data-processing agreement acceptance before activation.

### 3. College Administrator

**Goal:** configure and operate one approved institution.

Required:
- Accept owner-issued invitation and complete verified account setup.
- Institution profile, logo, campuses, academic calendar/year, timezone and contact details.
- Configure departments, programmes, courses, classes/sections, semesters and subject mappings.
- Invite/manage users, roles, designations, scopes and account status.
- Approve/reject student, parent, faculty and staff access requests.
- Configure academic policies, grading, attendance, exams, fee categories and workflow approvals.
- Audit log, data export, backup status, retention settings and support escalation.
- No access to another institution.

### 4. Principal / Vice Principal

**Goal:** oversee institutional performance and approve leadership-level actions.

Required:
- Institution-level dashboards and reports with role-appropriate detail.
- Academic calendar, department performance, attendance trends, exam/result publication oversight.
- Review escalated leave, notices and policy exceptions.
- Approval queues and delegation with clear accountability.
- No unrestricted finance verification unless separately granted.

### 5. HOD

**Goal:** run one department.

Required:
- Only assigned department's students, staff, courses and performance.
- Workload/subject allocation, class timetable visibility and department planning.
- Attendance/marks/assignment oversight within scope.
- Review leave and escalation queues only for assigned department.
- Department reports and notices.

### 6. Faculty / Class Advisor

**Goal:** teach assigned courses and support assigned classes.

Required:
- Faculty: course-scoped rosters, attendance, coursework, assignment submissions, assessment entry and feedback.
- Class Advisor: explicitly assigned class roster, attendance overview, student support and class notices.
- Timetable, substitution/cover workflow, leave and notifications.
- Grade/attendance change history and deadlines.
- No access to unrelated courses/classes or unpublished institutional data beyond their grant.

### 7. Exam Cell

**Goal:** run examinations accurately and securely.

Required:
- Exam schedules, course mapping, candidate lists, hall tickets, eligibility holds and exception approvals.
- Seating plans, room capacity, duplicate seat prevention and bulk import/export.
- Marks entry validation, moderation, result publication approvals and immutable result history.
- Recheck/revaluation workflow and downloadable/printable documents.

### 8. Accounts / Finance

**Goal:** manage student billing and reconcile money.

Required:
- Fee heads, term schedules, student invoices, waivers/scholarships and due dates.
- Payment requests with evidence, independent verification and receipt generation.
- Reconciliation, reversals/refunds, audit trail and finance reports.
- Payment gateway integration only with signed server-side webhooks and idempotent reconciliation.
- Least-privilege access to financial records; no access to unrelated academic/private data.

### 9. Admissions / HR / Librarian / Placement / Hostel / Transport / Support Staff

**Goal:** complete one operational responsibility without broad access.

Required:
- Admissions: applicant/student intake, document checklist and conversion to approved student records.
- HR: staff profiles, contracts/qualifications, leave, attendance and onboarding.
- Librarian: catalogue, copies, issue/return, overdue notices and fines.
- Placement: opportunities, eligibility, applications, employer events and outcomes.
- Hostel/Transport: explicit allocation models before student lookup or sensitive data access.
- Support: ticket queues, assignment, priority, internal notes, response SLA and escalation.
- Every role must be scoped to its assigned function and audited.

### 10. Student

**Goal:** complete academic and administrative tasks from one reliable account.

Required:
- Secure onboarding and profile correction request.
- Personal timetable, calendar, course materials, assignments and submission receipts.
- Attendance history with correction/appeal request.
- Exam schedule, hall ticket, published results, GPA/CGPA and revaluation requests.
- Fee ledger, payment status and official receipts.
- Library circulation, notices, support tickets, leave requests and placement opportunities.
- Mobile-first, accessible interface; notifications with preferences.
- Download/export of personal records and transparent privacy controls.

### 11. Parent / Guardian

**Goal:** see only the linked student's authorized progress.

Required:
- Verified relationship before any student data is visible.
- Explicit student/institution consent policy appropriate to age and local law.
- Read-only academic progress, attendance, published results, fee status, notices and support.
- Multiple linked students with clear switching and no cross-student leakage.
- No access to private messages, draft marks or unrelated student data by default.

## Cross-cutting requirements currently incomplete or requiring stronger verification

- Platform owner and institution invitation/account recovery flows.
- Email verification, password reset, MFA and privileged-session controls.
- Full route-by-route authorization and tenant-consistency review, including database foreign-key consistency for tenant-owned relationships.
- Production object storage, malware scanning, signed short-lived downloads, retention and tested restore.
- Encrypted backups, recovery-point/recovery-time targets and scheduled restore drills.
- Notification delivery (email/SMS/push), retries, delivery status and user preferences.
- Payment gateway, signed webhook verification, idempotency, reconciliation, refunds and receipts.
- Privacy notice, consent records, retention/deletion/export policy, data-processing agreements and incident response.
- Multi-role account handling and safe active-role switching.
- Designation separated from permission role; configurable approval chains and delegation.
- Accessibility, keyboard navigation, screen-reader labels, responsive layouts and localization.
- End-to-end tests for each persona, abuse cases, concurrency, load and recovery.
- Operational monitoring, error alerts, audit retention, service-level objectives and support runbooks.
- Accurate product copy and deployment documentation; remove fake demo metrics from all production paths.

## Recommended implementation order

### P0 — Platform identity and college authorization
1. Create separate platform identity/session model and platform login.
2. Implement one-time owner bootstrap for Bharath / k.bharath6474@gmail.com with display title Founder & Chief Authorizer.
3. Implement institution application, review, approval/rejection and tenant provisioning.
4. Implement first College Admin invitation and forced setup.
5. Implement platform institution lifecycle routes, platform audit log and a real database-backed owner console.
6. Remove demo platform store from every production route; keep any fixtures isolated and visibly labelled as local-only test fixtures.

### P1 — Security and account lifecycle
1. Email verification, password reset, MFA and session/device management.
2. Complete tenant/resource authorization matrix and cross-tenant negative tests.
3. Database tenant-consistency constraints and secure audit coverage.
4. Private object storage, malware scanning, retention and backup/restore tests.

### P2 — Complete institutional workflows
1. Complete admissions, HR, finance reconciliation, exam exception/revaluation, library and placement workflows.
2. Complete hostel/transport allocation before granting student-level access.
3. Multi-role switching, designation model, delegation and approval chains.
4. Notification delivery and reliable background jobs.

### P3 — Production quality and launch
1. Accessibility and mobile usability review.
2. End-to-end tests per persona and security/load testing.
3. Production monitoring, incident response, operational runbooks and recovery drills.
4. Reconcile README, environment examples, CI, deployment topology and actual live URLs.
5. Pilot with one authorized institution only after all P0/P1 release gates pass.

## Release rule

Do not call EDU_ONE production-ready merely because a build passes or the API returns HTTP 200. A release requires verified authentication, role and tenant isolation, real persistence, invitation/recovery, tested backups, operational monitoring, accessible end-to-end workflows and institution-approved policies. Never fabricate colleges, staff, students, transactions, metrics or approvals.
