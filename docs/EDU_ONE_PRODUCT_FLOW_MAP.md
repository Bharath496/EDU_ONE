# EDU_ONE Product Flow Map

Reviewed: 2 December 2026  
Repository: `Bharath496/EDU_ONE`  
Working branch: `know-envi-rebuild`  
Scope: source-level route, API, identity, data, navigation and deployment review. Production data was not queried or modified during this review.

## 1. Product boundaries

EDU_ONE has two distinct experiences that must never be confused:

- **Portfolio demo:** `/dashboard`, `/modules/*`, and `/admin/*`. These pages use browser-local demo state and fictional sample data. They are not the institutional system of record.
- **Live institutional workspace:** `/institutional/*`. These pages call authenticated, database-backed `/v1/*` APIs.
- **Platform control plane:** `/platform/*`. This is a separate identity and token from every institution account. The Platform Owner authorizes institutions and controls onboarding; this role does not grant automatic access to college records.

The API disables legacy unversioned demo endpoints unless `EDUONE_DEMO_MODE=true`. The live institutional and platform APIs are versioned and use separate authentication dependencies.

## 2. Public and platform route map

| User journey | Frontend route | API/data transition |
|---|---|---|
| Public product entry | `/` | Sends visitors to institution application or institutional access |
| College application | `/apply-institution` | `POST /v1/platform/applications`; creates an `InstitutionApplication` |
| Owner sign-in | `/platform/sign-in` | `POST /v1/platform/auth/login`; creates a platform session |
| Owner console | `/platform` | Reads applications, institution directory and platform audit |
| Application decision | Owner console | `POST /v1/platform/applications/{id}/decision`; approval creates an inactive institution in `awaiting_admin` |
| First administrator invitation | Owner console → institution directory | `POST /v1/platform/institutions/{id}/admin-invitations`; stores a hashed, single-use token with 48-hour expiry and sends the setup link by configured SMTP |
| Administrator setup | `/platform/accept-invitation` | `POST /v1/platform/invitations/verify`, then `POST /v1/platform/invitations/accept`; creates the institution `User` and `College Admin` role |
| Institution sign-in | `/auth/sign-in` | `POST /v1/auth/login`; requires institution code, email and password |
| Institution account request | `/auth/sign-up` | `POST /v1/auth/register`; creates a pending `RegistrationRequest`, not an active user |
| Owner one-time bootstrap | `/platform/setup` | One-time, configured setup token; not a public registration path |

## 3. Institutional route map

The live workspace uses `/institutional/*` pages and the `/v1/*` API. The old `/modules/*` pages are demo-only and must not be destinations for authenticated institutional accounts.

| Page | Primary data/workflow |
|---|---|
| `/institutional` | Role-specific workspace overview; student, attendance, course, exam, result, assignment, fee, timetable, calendar and placement summaries |
| `/institutional/academics` | Courses, exams, assignments, result publication, submissions, grading and GPA |
| `/institutional/structure` | Departments, programmes and classes |
| `/institutional/users` | College Admin user creation, role grants and class/course scope assignments |
| `/institutional/registrations` | College Admin approval/rejection of pending account requests and parent-link verification |
| `/institutional/attendance` | Course attendance sessions, bulk attendance and session locking |
| `/institutional/timetable` | Calendar and role-specific personal/linked timetables |
| `/institutional/grading` | Institution grading bands and GPA policy |
| `/institutional/hall-tickets` | Eligibility policy, ticket issuance/recheck and seating |
| `/institutional/finance` | Fee invoices and payment-request verification |
| `/institutional/library` | Catalogue, loans and circulation |
| `/institutional/placements` | Opportunities and student applications |
| `/institutional/hr` | Staff profiles and HR operations |
| `/institutional/leaves` | Self-service leave requests and role-scoped review |
| `/institutional/announcements` | Institutional notices and read receipts |
| `/institutional/support` | Student and institution support tickets |
| `/institutional/audit` | Institution-scoped audit history |
| `/institutional/analytics` | Explainable student-support signals with human review |

A shared authenticated navigation shell is now attached to `/institutional/*`. Its role map links to the live institutional routes. The sidebar, mobile navigation and command palette must not send a live user to local demo modules. The public homepage now links to the Platform Office sign-in. The shared shell routes its logo to the correct workspace and revokes the server session when the user signs out.

## 4. Core account and data workflows

### A. College onboarding

```text
College representative
  -> institution application
  -> InstitutionApplication(status=submitted)
  -> Platform Owner review
  -> approved: Institution(is_active=false, onboarding_status=awaiting_admin)
  -> first College Admin invitation
  -> token hash stored; raw token sent only in email link
  -> admin verifies invitation and sets password
  -> User + UserRole("College Admin")
  -> Institution becomes active
  -> administrator signs in with institution code
```

Existing active institutions with no College Admin are also eligible for a first-admin invitation. Accepting that invitation must preserve the institution's existing active state. A suspended institution must not accept a new first-admin invitation until it is reactivated.

### B. Student/staff/parent registration

```text
Applicant
  -> institution code
  -> public registration options (active departments/programmes/classes)
  -> sign-up with requested role and role-specific details
  -> RegistrationRequest(status=pending, password_hash=...)
  -> College Admin reviews in /institutional/registrations
  -> reject: request becomes rejected
  -> approve: User + UserRole are created
       Student -> StudentProfile is created
       HOD/Faculty -> department-bound role grant
       Class Advisor -> approved class assignment
       Parent -> unverified/verified ParentStudentLink workflow
  -> applicant signs in using institution code
```

A pending applicant who tries to sign in receives an explicit “awaiting administrator approval” response. Student registration requests are an institution-level workflow; they do not belong in the Platform Owner's college-authorization queue.

### C. Authenticated request and data scope

```text
Browser
  -> HttpOnly refresh cookie / short-lived access token
  -> FastAPI dependency validates token
  -> reload active User, Institution and current UserRole grants from DB
  -> build AccessContext (tenant + roles + department/class/course assignments)
  -> route checks permission and resource ownership/scope
  -> tenant-filtered SQLAlchemy query
  -> response marked Cache-Control: no-store
  -> key mutations create institution audit events
```

Platform Owner tokens use a separate principal type and platform session. An institutional token is not accepted by platform-owner routes, and a platform token is not accepted by institutional routes.

## 5. Data ownership map

| Data | Owner/scope | Main relationships |
|---|---|---|
| Institution application | Platform control plane | Representative, review status, review note, approved institution |
| Institution | Platform control plane | Institution code, lifecycle state, tenant users and academic structure |
| PlatformOwner / PlatformSession | Platform control plane | Separate login and rotating refresh sessions |
| CollegeAdminInvitation | Platform control plane, tied to one institution | Email, full name, hashed single-use token, expiry, accepted timestamp |
| User / UserRole | One institution | Institution ID, email, active state, role grants |
| RegistrationRequest | One institution | Requested role, password hash, department/class/student details, review state |
| StudentProfile | One institution | User, registration number, department, programme, semester and class |
| ParentStudentLink | One institution | Parent user, student profile, relationship and verification state |
| StaffAssignment | One institution | User, class/course scope and permission |
| AcademicCourse / CourseEnrollment | One institution | Department/class, semester, enrolled student profiles |
| AttendanceSession / AttendanceRecord | One institution | Course session and student attendance |
| Exam / ExamResult | One institution | Course, assessment weight, student marks and publication state |
| Assignment / Submission / AssignmentFile | One institution | Course, student submission, private file metadata/storage |
| FeeInvoice / FeePayment | One institution | Student profile, invoice, pending/verified/rejected payment |
| AuditEvent | One institution | Actor, action, resource and timestamp |
| PlatformAuditEvent | Platform control plane | Platform owner action, target resource and timestamp |

## 6. Source-level issues found and work applied

1. **Active ABC College could not receive its first administrator invitation.** The API only accepted `awaiting_admin` inactive institutions, while ABC was already active. The invitation lifecycle now accepts an active institution only when it has no College Admin; acceptance preserves the existing active state. New onboarding still activates a newly approved tenant after the first admin accepts.
2. **Platform directory did not tell the owner whether a College Admin existed.** The institution response now includes `has_college_admin`, derived from actual role grants. The owner console shows the first-admin form for active, unadministered institutions and for new tenants awaiting their first administrator.
3. **Live workspace navigation pointed at demo modules.** The old `/modules/*` pages read browser-local `useEduStore` data. A live role-based navigation map and shared `/institutional` layout now connect the institutional routes instead. Mobile navigation follows the same map.
4. **Live TopBar alerts were derived from local demo student/fee/notice fixtures.** Demo-derived alert counts are now disabled for live institutional sessions; they must later be replaced by an authenticated alert API.
5. **Live institutional users had no shared navigation shell.** A layout is now attached to `/institutional/*`; role-specific route visibility is mapped separately from the demo workspace. The shell redirects users away from unauthorized institutional destinations, while each page and API still enforce authorization independently.
6. **Preview database isolation and migration are repaired.** Preview now targets the separate `edu_one_preview` database on the same Neon endpoint/cluster; Production remains on `neondb`. Preview-only Alembic migrations and ABC structure seeding completed. The Preview API readiness endpoint and ABC registration-options endpoint returned HTTP 200 with 4 departments, 6 programmes and 36 classes. This is database-level separation, not a separate Neon branch. The earlier Preview startup briefly used the shared endpoint before the environment split was completed; the database was already at migration revision 0020 and the ABC structure already existed, so no pending migration or duplicate seed rows were applied.\n7. **Production SMTP is not configured; a manual delivery fallback exists.** The Platform Office can display/copy the one-time invitation URL and open a prefilled Gmail compose handoff when SMTP is unavailable. No invitation has been created or sent yet.
8. **The demo platform admin store remains separate.** `/admin/*` and `platform-store.ts` contain fictional/local demo tenants and users. They are not the source of truth for the live Platform Owner console.

## 7. Release and verification gates

- Keep all changes on `know-envi-rebuild`; do not rewrite or reset `main`.
- Run full frontend lint, TypeScript check and production build.
- Run the complete API suite, Alembic migration validation and PostgreSQL/API integration workflow.
- Confirm the new active-institution invitation test passes and the existing new-tenant invitation test remains green.
- Wait for frontend and API preview deployments to become READY, verify the preview database target and apply Alembic migrations only to the confirmed preview database, then test public application, owner sign-in, ABC invitation form visibility, invitation verification/acceptance, administrator sign-in and student registration approval.
- Current branch CI and dependency-audit workflows passed at commit `c033f2e4f89b018291ec37e37df2d57f6d110efe`; frontend Preview and API Preview deployments are READY. Production deployment remains a separate release decision and has not been performed.
- Do not reset, reseed or replace the production database. Preserve ABC College and existing student registration requests.
- Configure an outbound email provider before sending the first administrator invitation. Never place SMTP credentials or invitation tokens in logs or documentation.
- Follow with route-by-route authorization tests, cross-tenant negative tests, backup/restore verification, password recovery/MFA and notification delivery.

## 8. Reference design checks

The architecture review uses the following external design references as checks, not as a substitute for source verification:

- Microsoft multitenant identity guidance: keep identity and tenant membership explicit, and enforce tenant boundaries at authorization time.
- OWASP Multi-Tenant Security Cheat Sheet: derive tenant context from verified identity, scope queries and audit events, and test cross-tenant denial paths.
- AWS SaaS authorization guidance: standardize tenant onboarding and apply authorization enforcement at every protected API.



## 8.1. Preview database and invitation delivery repairs

- Vercel Preview now uses a dedicated `edu_one_preview` database, separate from Production's `neondb` database. Preview-only `DATABASE_URL`, `POSTGRES_URL`, unpooled/Prisma URLs and database-name variables point to `edu_one_preview`; Production and Development remain on `neondb`. Preview Alembic migrations run during FastAPI lifespan only when `VERCEL_ENV=preview` and `EDUONE_AUTO_MIGRATE_PREVIEW_DB=true`; a PostgreSQL advisory lock prevents concurrent cold starts from running the same migration chain simultaneously. Production does not run this automatic migration path.
- API CORS and trusted-origin allowlists are split by environment: Production accepts the production frontend origin, Preview accepts the branch preview frontend origin, and local Development accepts localhost. `EDUONE_PUBLIC_URL` is also environment-specific so preview invitation links stay inside Preview.
- First College Administrator invitations no longer fail when SMTP is unavailable. The API keeps the hashed, single-use 48-hour invitation and returns the raw setup URL once to the authenticated Platform Owner. The Platform Office provides a copy action and a prefilled Gmail compose link. SMTP delivery remains preferred when configured.
- The manual Gmail link is a bearer credential: send it only to the intended administrator. It is not persisted in plaintext and cannot be retrieved after leaving the dashboard.
- Preview verification performed: frontend routes `/platform/sign-in`, `/auth/sign-up` and `/platform/accept-invitation` return HTTP 200; API `/ready` and ABC registration-options return HTTP 200. A fresh Preview database has no Platform Owner bootstrap account yet; no Preview owner setup token or account was created.
- The root lockfile remains stale and no deterministic frontend lockfile has been committed. The passing CI install/audit commands currently resolve from `apps/web/package.json` using `npm install`, not `npm ci`.

## 9. Remaining roadmap

### P0 — Finish the onboarding path
- Optionally configure an outbound email provider for production. Until then, use the authenticated Platform Office's one-time Gmail handoff; never report SMTP delivery unless confirmed.
- Add invitation status visibility (pending, accepted, expired), revoke/resend controls and delivery-failure audit events.
- Preview deployments for the current branch are READY; the Preview API readiness and ABC registration-options endpoints return HTTP 200. Complete browser-level end-to-end checks for the first-admin flow and student approval queue.
- Exercise the ABC first-admin flow end-to-end in Preview, including invitation creation, one-time link verification, acceptance and administrator sign-in. Do not change Production institution records.
- Exercise the existing pending student request in the institution admin queue only after confirming its current request ID and details; preserve its status and applicant data unless the user explicitly approves the decision.
- Configure a production SMTP provider if automated invitation delivery is required. Until then, use the authenticated one-time Gmail handoff and verify the intended recipient.
- Correct dependency reproducibility: the root `package-lock.json` still describes an older Next.js 14.2.35 frontend and obsolete workspace metadata, while `apps/web/package.json` pins Next.js 15.5.29. CI currently uses `npm install` and therefore does not validate a committed, deterministic frontend lockfile. Generate and commit a fresh `apps/web/package-lock.json` with the project’s supported Node/npm toolchain, then change CI/deployment installation to `npm ci` only after verifying the Vercel project root/install settings.

### P1 — Identity lifecycle and navigation
- Add email verification, password reset, recovery and MFA for Platform Owner and institutional users.
- Replace live TopBar's empty demo-alert fallback with a tenant-scoped alerts/notifications API.
- Complete route-level E2E tests for each role and every sidebar/mobile navigation destination.
- Review all institutional page role guards against the server permission matrix; UI visibility must remain convenience only.
- Add transactional account provisioning so a user and dependent StudentProfile/parent/staff records cannot be left partially created.

### P2 — Operational reliability
- Add a transactional notification outbox with retries and delivery receipts for invitations, registration decisions, notices, leave decisions and support updates.
- Add backup/restore drills, private file-storage recovery, data export and retention workflows.
- Improve audit coverage for sensitive reads, role/scope changes, payment verification, result publication and file downloads.
- Add institution lifecycle notifications and a safe offboarding/export process.

### P3 — Complete institutional operations
- Finish the remaining admissions, HR, finance reconciliation, exam revaluation, hostel and transport workflows.
- Add multi-role account handling, explicit designation versus permission role, delegated approvals and approval-chain configuration.
- Replace remaining demo-only module pages with database-backed institutional pages before exposing those capabilities in live navigation.
- Add accessibility, responsive QA, load tests and cross-tenant denial tests.

### P4 — Launch readiness
- Add production monitoring, error alerts, support runbooks and tested recovery objectives.
- Verify all institution data relationships and tenant ownership constraints.
- Pilot with ABC only after invitation, admin sign-in, student approval, role-specific workflows and backups are independently verified.
- Keep platform-owner access separate from institutional student, staff, academic and financial data.
